#!/usr/bin/env python3
"""Generic Gerber / Excellon / Render / UV -> 4-Channel PBR & Exploded Stack Compiler.

Upstream reusable engine in `ai-digital-fabrication/tools/fab_cockpit/`.
Supports three surface compilation pipelines:
  1. `gerber_direct`: Direct RS-274X Gerber + Excellon rasterization (no KiCad PNGs needed).
  2. `render_classify`: Chroma-guarded 5-material classification from dual-face renders.
  3. `uv_artwork`: Full-color dual-face UV artwork + exposed ENIG pads + tactile ink relief.

Every pipeline outputs the unified 4-channel PBR texture stack:
  - `albedo` (RGBA)
  - `mrha`   (R=Metalness, G=Roughness, B=Height/Bump, A=Alpha/FR-4 flag)
  - Exploded process-stack transparent sheets (`cu`, `mask`, `silk` or `uv`)
  - Exact ear-clipped board outline mesh (`pts`, `tris`, `holes`, `cutouts`)
"""

from __future__ import annotations

import json
import math
import re
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


# ---------------------------------------------------------------------------
# 1. Exact Gerber Edge_Cuts (G01/G02/G03) & Excellon Drill Geometry Parsers
# ---------------------------------------------------------------------------

def signed_area(poly: list[tuple[float, float]]) -> float:
    s = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return 0.5 * s


def parse_gerber_scale(gbr_text: str) -> float:
    """Detect Gerber coordinate divisor from %FSLAXabYcd*% (default 4.6 -> 1e6)."""
    m = re.search(r"%FS[LT][AI]X(\d)(\d)Y(\d)(\d)\*%", gbr_text)
    if m:
        dec = int(m.group(2))
        unit_scale = 25.4 if "%MOIN*%" in gbr_text else 1.0
        return (10.0 ** dec) / unit_scale
    return 1_000_000.0


def _tessellate_arc(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    di: float,
    dj: float,
    cw: bool,
    arc_step_deg: float = 4.0,
) -> list[tuple[float, float]]:
    cx, cy = x0 + di, y0 + dj
    r = math.hypot(x0 - cx, y0 - cy)
    if r < 1e-6:
        return [(x1, y1)]
    a0 = math.atan2(y0 - cy, x0 - cx)
    a1 = math.atan2(y1 - cy, x1 - cx)
    da = a1 - a0
    if cw:
        while da >= 0:
            da -= 2 * math.pi
        if abs(x1 - x0) < 1e-4 and abs(y1 - y0) < 1e-4:
            da = -2 * math.pi
    else:
        while da <= 0:
            da += 2 * math.pi
        if abs(x1 - x0) < 1e-4 and abs(y1 - y0) < 1e-4:
            da = 2 * math.pi
    steps = max(4, int(math.ceil(abs(math.degrees(da)) / arc_step_deg)))
    pts: list[tuple[float, float]] = []
    for k in range(1, steps + 1):
        if k == steps:
            pts.append((x1, y1))
        else:
            ang = a0 + da * (k / steps)
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return pts


def parse_gerber_outline_with_arcs(
    gbr_text: str, arc_step_deg: float = 4.0, stitch_tol: float = 0.04
) -> list[list[tuple[float, float]]]:
    """Parse G01 linear segments and G02/G03 circular arcs (I/J) into closed loops sorted by |area| desc."""
    scale = parse_gerber_scale(gbr_text)
    mode = 1  # 1=linear, 2=CW, 3=CCW
    cur_x, cur_y = 0.0, 0.0
    segs: list[tuple[tuple[float, float], tuple[float, float]]] = []
    coord_pat = re.compile(r"(?:X(-?\d+))?(?:Y(-?\d+))?(?:I(-?\d+))?(?:J(-?\d+))?D0([12])\*")

    for raw in gbr_text.splitlines():
        line = raw.strip()
        if not line or line.startswith("%") or line.startswith("G04"):
            continue
        if "G01" in line:
            mode = 1
        elif "G02" in line:
            mode = 2
        elif "G03" in line:
            mode = 3

        m = coord_pat.search(line)
        if not m:
            continue
        nx = int(m.group(1)) / scale if m.group(1) is not None else cur_x
        ny = int(m.group(2)) / scale if m.group(2) is not None else cur_y
        di = int(m.group(3)) / scale if m.group(3) is not None else 0.0
        dj = int(m.group(4)) / scale if m.group(4) is not None else 0.0
        op = m.group(5)

        if op == "1":
            if mode == 1 or (abs(di) < 1e-7 and abs(dj) < 1e-7):
                if math.hypot(nx - cur_x, ny - cur_y) > 1e-5:
                    segs.append(((cur_x, cur_y), (nx, ny)))
            else:
                prev = (cur_x, cur_y)
                for pt in _tessellate_arc(cur_x, cur_y, nx, ny, di, dj, cw=(mode == 2), arc_step_deg=arc_step_deg):
                    segs.append((prev, pt))
                    prev = pt
        cur_x, cur_y = nx, ny

    def key(pt: tuple[float, float]) -> tuple[int, int]:
        return (round(pt[0] / stitch_tol), round(pt[1] / stitch_tol))

    adj: dict[tuple[int, int], list[tuple[int, tuple[float, float]]]] = {}
    for idx, (a, b) in enumerate(segs):
        adj.setdefault(key(a), []).append((idx, b))
        adj.setdefault(key(b), []).append((idx, a))

    used = [False] * len(segs)
    loops: list[list[tuple[float, float]]] = []
    for i, (a, b) in enumerate(segs):
        if used[i]:
            continue
        used[i] = True
        chain = [a, b]
        while True:
            cur = chain[-1]
            found = False
            for e_idx, nxt in adj.get(key(cur), []):
                if not used[e_idx]:
                    used[e_idx] = True
                    chain.append(nxt)
                    found = True
                    break
            if not found:
                break
        if len(chain) >= 4:
            if math.hypot(chain[0][0] - chain[-1][0], chain[0][1] - chain[-1][1]) < 0.25:
                chain.pop()
            loops.append(chain)

    loops.sort(key=lambda lp: abs(signed_area(lp)), reverse=True)
    return loops


def simplify_loop(pts: list[tuple[float, float]], min_dist: float = 0.45) -> list[tuple[float, float]]:
    if len(pts) <= 120:
        return list(pts)
    out = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) >= min_dist:
            out.append(p)
    if len(out) > 3 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < min_dist * 0.5:
        out.pop()
    return out


def ear_clip_triangulate(poly: list[tuple[float, float]]) -> tuple[list[tuple[float, float]], list[tuple[int, int, int]]]:
    pts = list(poly)
    if signed_area(pts) < 0:
        pts.reverse()
    idxs = list(range(len(pts)))
    tris: list[tuple[int, int, int]] = []

    def cross(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    def pt_in_tri(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> bool:
        c1 = cross(a, b, p)
        c2 = cross(b, c, p)
        c3 = cross(c, a, p)
        return (c1 >= -1e-9 and c2 >= -1e-9 and c3 >= -1e-9) or (c1 <= 1e-9 and c2 <= 1e-9 and c3 <= 1e-9)

    guard = 0
    while len(idxs) > 3 and guard < len(pts) * len(pts):
        guard += 1
        ear_found = False
        m = len(idxs)
        for i in range(m):
            i0, i1, i2 = idxs[(i - 1) % m], idxs[i], idxs[(i + 1) % m]
            a, b, c = pts[i0], pts[i1], pts[i2]
            if cross(a, b, c) <= 1e-8:
                continue
            blocked = False
            for j in idxs:
                if j in (i0, i1, i2):
                    continue
                if pt_in_tri(pts[j], a, b, c):
                    blocked = True
                    break
            if not blocked:
                tris.append((i0, i1, i2))
                idxs.pop(i)
                ear_found = True
                break
        if not ear_found:
            break
    if len(idxs) == 3:
        tris.append((idxs[0], idxs[1], idxs[2]))
    return pts, tris


def parse_excellon_drills(drl_text: str, plated: bool = True) -> list[dict[str, Any]]:
    tools: dict[str, float] = {}
    cur_tool: str | None = None
    holes: list[dict[str, Any]] = []
    unit_scale = 25.4 if "INCH" in drl_text.upper() else 1.0
    for raw in drl_text.splitlines():
        line = raw.strip()
        if not line or line.startswith(";"):
            continue
        m_tool = re.match(r"^(T\d+)C([\d.]+)", line)
        if m_tool:
            tools[m_tool.group(1)] = float(m_tool.group(2)) * unit_scale
            continue
        m_sel = re.match(r"^(T\d+)$", line)
        if m_sel and m_sel.group(1) in tools:
            cur_tool = m_sel.group(1)
            continue
        m_xy = re.match(r"^X(-?[\d.]+)Y(-?[\d.]+)", line)
        if m_xy and cur_tool:
            holes.append(
                {
                    "x": float(m_xy.group(1)) * unit_scale,
                    "y": float(m_xy.group(2)) * unit_scale,
                    "dia": tools[cur_tool],
                    "plated": plated,
                }
            )
    return holes


# ---------------------------------------------------------------------------
# 2. Direct RS-274X Gerber Rasterizer (C / R / O / RoundRect / G36-G37 / Arcs)
# ---------------------------------------------------------------------------

def _parse_apertures(gbr_text: str) -> dict[int, dict[str, Any]]:
    """Parse %ADD<d>C/R/O/P/RoundRect,...*% aperture definitions."""
    apertures: dict[int, dict[str, Any]] = {}
    for m in re.finditer(r"%ADD(\d+)([A-Za-z_][A-Za-z0-9_]*),([^%*]+)\*%", gbr_text):
        dcode = int(m.group(1))
        kind = m.group(2)
        params = [float(x) for x in m.group(3).split("X") if x.strip()]
        if kind == "C" and params:
            apertures[dcode] = {"kind": "C", "dia": params[0]}
        elif kind in ("R", "O") and len(params) >= 2:
            apertures[dcode] = {"kind": kind, "w": params[0], "h": params[1]}
        elif kind == "RoundRect" and len(params) >= 9:
            r = params[0]
            xs = [params[1], params[3], params[5], params[7]]
            ys = [params[2], params[4], params[6], params[8]]
            apertures[dcode] = {
                "kind": "RoundRect",
                "r": r,
                "w": (max(xs) - min(xs)) + 2 * r,
                "h": (max(ys) - min(ys)) + 2 * r,
                "cx": 0.5 * (max(xs) + min(xs)),
                "cy": 0.5 * (max(ys) + min(ys)),
            }
        elif params:
            apertures[dcode] = {"kind": "C", "dia": max(params[0], 0.15)}
    return apertures


def rasterize_gerber_layer(
    gbr_text: str,
    bbox_mm: tuple[float, float, float, float],
    side: str,
    size_px: tuple[int, int],
) -> Image.Image:
    """Rasterize a single RS-274X Gerber layer to an 8-bit grayscale mask Image (0 or 255)."""
    xmin, ymin, xmax, ymax = bbox_mm
    bw, bh = xmax - xmin, ymax - ymin
    w_px, h_px = size_px
    px_per_mm = w_px / bw
    scale = parse_gerber_scale(gbr_text)
    apertures = _parse_apertures(gbr_text)

    img = Image.new("L", (w_px, h_px), 0)
    draw = ImageDraw.Draw(img)

    def to_px(gx: float, gy: float) -> tuple[float, float]:
        u = (gx - xmin) / bw
        if side == "B":
            u = 1.0 - u
        v = (ymax - gy) / bh
        return (u * w_px, v * h_px)

    def flash(ap: dict[str, Any], gx: float, gy: float, val: int) -> None:
        px, py = to_px(gx, gy)
        kind = ap["kind"]
        if kind == "C":
            r = max(0.7, ap["dia"] * 0.5 * px_per_mm)
            draw.ellipse((px - r, py - r, px + r, py + r), fill=val)
        elif kind == "R":
            rw = max(0.8, ap["w"] * 0.5 * px_per_mm)
            rh = max(0.8, ap["h"] * 0.5 * px_per_mm)
            draw.rectangle((px - rw, py - rh, px + rw, py + rh), fill=val)
        elif kind in ("O", "RoundRect"):
            rw = max(0.8, ap["w"] * 0.5 * px_per_mm)
            rh = max(0.8, ap["h"] * 0.5 * px_per_mm)
            rr = ap.get("r", min(ap["w"], ap["h"]) * 0.48) * px_per_mm
            draw.rounded_rectangle((px - rw, py - rh, px + rw, py + rh), radius=max(1.0, rr), fill=val)

    def stroke(ap: dict[str, Any], x0: float, y0: float, x1: float, y1: float, val: int) -> None:
        p0 = to_px(x0, y0)
        p1 = to_px(x1, y1)
        dia_mm = ap.get("dia", min(ap.get("w", 0.15), ap.get("h", 0.15)))
        lw = max(1, int(round(dia_mm * px_per_mm)))
        draw.line([p0, p1], fill=val, width=lw)
        if lw >= 3:
            r = lw * 0.5
            draw.ellipse((p0[0] - r, p0[1] - r, p0[0] + r, p0[1] + r), fill=val)
            draw.ellipse((p1[0] - r, p1[1] - r, p1[0] + r, p1[1] + r), fill=val)

    cur_x, cur_y = 0.0, 0.0
    cur_ap: dict[str, Any] = {"kind": "C", "dia": 0.15}
    mode = 1
    polarity = 255
    in_region = False
    region_pts: list[tuple[float, float]] = []

    d_sel_pat = re.compile(r"^(?:G54)?D(\d+)\*$")
    coord_pat = re.compile(r"(?:X(-?\d+))?(?:Y(-?\d+))?(?:I(-?\d+))?(?:J(-?\d+))?D0([123])\*")

    for raw in gbr_text.splitlines():
        line = raw.strip()
        if not line or line.startswith("G04"):
            continue
        if line.startswith("%"):
            if "%LPC*%" in line:
                polarity = 0
            elif "%LPD*%" in line:
                polarity = 255
            continue
        if line.startswith("G36"):
            in_region = True
            region_pts = []
            continue
        if line.startswith("G37"):
            if len(region_pts) >= 3:
                draw.polygon(region_pts, fill=polarity)
            in_region = False
            region_pts = []
            continue
        if "G01" in line:
            mode = 1
        elif "G02" in line:
            mode = 2
        elif "G03" in line:
            mode = 3

        msel = d_sel_pat.match(line)
        if msel:
            code = int(msel.group(1))
            if code >= 10 and code in apertures:
                cur_ap = apertures[code]
            continue

        mc = coord_pat.search(line)
        if not mc:
            continue
        nx = int(mc.group(1)) / scale if mc.group(1) is not None else cur_x
        ny = int(mc.group(2)) / scale if mc.group(2) is not None else cur_y
        di = int(mc.group(3)) / scale if mc.group(3) is not None else 0.0
        dj = int(mc.group(4)) / scale if mc.group(4) is not None else 0.0
        op = mc.group(5)

        if in_region:
            if op == "2":
                if len(region_pts) >= 3:
                    draw.polygon(region_pts, fill=polarity)
                region_pts = [to_px(nx, ny)]
            elif op == "1":
                if mode == 1 or (abs(di) < 1e-7 and abs(dj) < 1e-7):
                    region_pts.append(to_px(nx, ny))
                else:
                    for pt in _tessellate_arc(cur_x, cur_y, nx, ny, di, dj, cw=(mode == 2), arc_step_deg=6.0):
                        region_pts.append(to_px(pt[0], pt[1]))
        else:
            if op == "1":
                if mode == 1 or (abs(di) < 1e-7 and abs(dj) < 1e-7):
                    stroke(cur_ap, cur_x, cur_y, nx, ny, polarity)
                else:
                    prev = (cur_x, cur_y)
                    for pt in _tessellate_arc(cur_x, cur_y, nx, ny, di, dj, cw=(mode == 2), arc_step_deg=6.0):
                        stroke(cur_ap, prev[0], prev[1], pt[0], pt[1], polarity)
                        prev = pt
            elif op == "3":
                flash(cur_ap, nx, ny, polarity)
        cur_x, cur_y = nx, ny

    return img


# ---------------------------------------------------------------------------
# 3. Direct Gerber -> 4-Channel PBR + Exploded Process Stack Compiler
# ---------------------------------------------------------------------------

def compile_gerber_face_pbr(
    cu_gbr: str,
    mask_gbr: str,
    silk_gbr: str,
    outer_loop: list[tuple[float, float]],
    cutout_loops: list[list[tuple[float, float]]],
    holes: list[dict[str, Any]],
    bbox_mm: tuple[float, float, float, float],
    side: str,
    soldermask_rgb: tuple[int, int, int] = (17, 21, 27),
    silk_rgb: tuple[int, int, int] = (244, 242, 236),
    target_w: int = 1280,
) -> dict[str, Image.Image]:
    """Compile one PCB face directly from RS-274X Gerbers into Albedo, MRHA, and 3 exploded sheets."""
    xmin, ymin, xmax, ymax = bbox_mm
    bw, bh = xmax - xmin, ymax - ymin
    target_h = int(round(target_w * bh / bw))
    size_px = (target_w, target_h)

    def loop_to_px(loop: list[tuple[float, float]]) -> list[tuple[float, float]]:
        pts = []
        for gx, gy in loop:
            u = (gx - xmin) / bw
            if side == "B":
                u = 1.0 - u
            v = (ymax - gy) / bh
            pts.append((u * target_w, v * target_h))
        return pts

    board_img = Image.new("L", size_px, 0)
    bdraw = ImageDraw.Draw(board_img)
    bdraw.polygon(loop_to_px(outer_loop), fill=255)
    for cut in cutout_loops:
        if len(cut) >= 3:
            bdraw.polygon(loop_to_px(cut), fill=0)
    board_mask = np.array(board_img) > 128

    cu_im = rasterize_gerber_layer(cu_gbr, bbox_mm, side, size_px)
    mask_open_im = rasterize_gerber_layer(mask_gbr, bbox_mm, side, size_px)
    silk_im = rasterize_gerber_layer(silk_gbr, bbox_mm, side, size_px)

    has_cu = np.array(cu_im) > 128
    mask_open = np.array(mask_open_im) > 128
    has_silk = np.array(silk_im) > 128

    m_gold = board_mask & mask_open & has_cu
    m_fr4 = board_mask & mask_open & (~has_cu)
    m_silk = board_mask & (~mask_open) & has_silk
    m_cu_under = board_mask & (~mask_open) & (~m_silk) & has_cu
    m_mask = board_mask & (~mask_open) & (~m_silk) & (~m_cu_under)

    # Physically calibrated Albedo
    sm_r, sm_g, sm_b = soldermask_rgb
    cu_under_rgb = (min(255, sm_r + 14), min(255, sm_g + 17), min(255, sm_b + 19))
    albedo = np.zeros((target_h, target_w, 4), dtype=np.uint8)
    albedo[m_mask] = [sm_r, sm_g, sm_b, 255]
    albedo[m_cu_under] = [cu_under_rgb[0], cu_under_rgb[1], cu_under_rgb[2], 255]
    albedo[m_silk] = [silk_rgb[0], silk_rgb[1], silk_rgb[2], 255]
    albedo[m_gold] = [250, 204, 86, 255]    # 24K ENIG immersion gold
    albedo[m_fr4] = [170, 140, 84, 255]     # Bare FR-4 fiberglass window

    # MRHA: R=Metalness, G=Roughness, B=Height, A=Alpha/FR4-flag
    mrha = np.zeros((target_h, target_w, 4), dtype=np.uint8)
    mrha[m_mask] = [0, 98, 128, 255]
    mrha[m_cu_under] = [16, 84, 162, 255]
    mrha[m_silk] = [0, 198, 174, 255]
    mrha[m_gold] = [246, 36, 108, 255]      # Metalness 0.96, Roughness 0.14
    mrha[m_fr4] = [0, 142, 86, 180]

    # Subtle height blur for clean 4-neighbor bump normals in WebGL 1.0
    h_im = Image.fromarray(mrha[:, :, 2], mode="L").filter(ImageFilter.GaussianBlur(radius=0.85))
    mrha[:, :, 2] = np.array(h_im)

    albedo_img = Image.fromarray(albedo, mode="RGBA")
    mrha_img = Image.fromarray(mrha, mode="RGBA")
    albedo_draw = ImageDraw.Draw(albedo_img)
    mrha_draw = ImageDraw.Draw(mrha_img)

    # Exploded process-stack transparent sheets
    cu_arr = np.zeros((target_h, target_w, 4), dtype=np.uint8)
    cu_arr[board_mask & has_cu] = [196, 146, 68, 224]
    cu_arr[m_gold] = [246, 200, 88, 255]
    cu_sheet = Image.fromarray(cu_arr, mode="RGBA")
    cu_draw = ImageDraw.Draw(cu_sheet)

    mask_arr = np.zeros((target_h, target_w, 4), dtype=np.uint8)
    mask_arr[board_mask & (~mask_open)] = [sm_r + 6, sm_g + 8, sm_b + 10, 232]
    mask_sheet = Image.fromarray(mask_arr, mode="RGBA")
    mask_draw = ImageDraw.Draw(mask_sheet)

    silk_arr = np.zeros((target_h, target_w, 4), dtype=np.uint8)
    silk_arr[m_silk] = [silk_rgb[0], silk_rgb[1], silk_rgb[2], 255]
    silk_sheet = Image.fromarray(silk_arr, mode="RGBA")

    # Punch PTH & NPTH drill holes
    for h in holes:
        u = (h["x"] - xmin) / bw
        if side == "B":
            u = 1.0 - u
        v = (ymax - h["y"]) / bh
        px, py = u * target_w, v * target_h
        r_px = max(1.1, (h["dia"] * 0.5) / bw * target_w)
        r_ring = r_px + max(1.0, 0.22 / bw * target_w)
        if h.get("plated", True):
            albedo_draw.ellipse((px - r_ring, py - r_ring, px + r_ring, py + r_ring), fill=(246, 200, 86, 255))
            mrha_draw.ellipse((px - r_ring, py - r_ring, px + r_ring, py + r_ring), fill=(244, 38, 108, 255))
            cu_draw.ellipse((px - r_ring, py - r_ring, px + r_ring, py + r_ring), fill=(246, 200, 88, 255))
        albedo_draw.ellipse((px - r_px, py - r_px, px + r_px, py + r_px), fill=(10, 12, 16, 255))
        mrha_draw.ellipse((px - r_px, py - r_px, px + r_px, py + r_px), fill=(40, 180, 0, 0))
        cu_draw.ellipse((px - r_px, py - r_px, px + r_px, py + r_px), fill=(0, 0, 0, 0))
        mask_draw.ellipse((px - r_ring, py - r_ring, px + r_ring, py + r_ring), fill=(0, 0, 0, 0))

    return {
        "albedo": albedo_img,
        "mrha": mrha_img,
        "cu": cu_sheet,
        "mask": mask_sheet,
        "silk": silk_sheet,
    }


def compile_gerber_zip_to_pbr(
    gerber_zip: Path,
    out_assets_dir: Path,
    soldermask_rgb: tuple[int, int, int] = (17, 21, 27),
    thickness_mm: float = 1.6,
    target_w: int = 1280,
) -> dict[str, Any]:
    """One-call generic compiler: KiCad Gerber ZIP -> board_mesh.json + PBR maps + 6 stack sheets."""
    out_assets_dir.mkdir(parents=True, exist_ok=True)
    stack_dir = out_assets_dir / "stack"
    stack_dir.mkdir(parents=True, exist_ok=True)

    layers: dict[str, str] = {}
    with zipfile.ZipFile(gerber_zip) as zf:
        for name in zf.namelist():
            low = Path(name).name.lower()
            if low.endswith("edge_cuts.gbr") or low.endswith(".gm1") or low.endswith(".gko"):
                layers["edge"] = zf.read(name).decode("utf-8", errors="replace")
            elif "b_cu" in low or low.endswith(".gbl"):
                layers["b_cu"] = zf.read(name).decode("utf-8", errors="replace")
            elif "f_cu" in low or low.endswith(".gtl"):
                layers["f_cu"] = zf.read(name).decode("utf-8", errors="replace")
            elif "b_mask" in low or low.endswith(".gbs"):
                layers["b_mask"] = zf.read(name).decode("utf-8", errors="replace")
            elif "f_mask" in low or low.endswith(".gts"):
                layers["f_mask"] = zf.read(name).decode("utf-8", errors="replace")
            elif "b_silk" in low or low.endswith(".gbo"):
                layers["b_silk"] = zf.read(name).decode("utf-8", errors="replace")
            elif "f_silk" in low or low.endswith(".gto"):
                layers["f_silk"] = zf.read(name).decode("utf-8", errors="replace")
            elif low.endswith("pth.drl") and "npth" not in low:
                layers["pth"] = zf.read(name).decode("utf-8", errors="replace")
            elif "npth" in low and low.endswith(".drl"):
                layers["npth"] = zf.read(name).decode("utf-8", errors="replace")

    if "edge" not in layers:
        raise ValueError(f"Edge_Cuts layer not found in {gerber_zip}")

    loops = parse_gerber_outline_with_arcs(layers["edge"])
    outer = loops[0]
    cutouts = loops[1:]

    xs = [p[0] for p in outer]
    ys = [p[1] for p in outer]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    bw, bh = xmax - xmin, ymax - ymin
    cx, cy = 0.5 * (xmin + xmax), 0.5 * (ymin + ymax)

    outer_centered = [(p[0] - cx, p[1] - cy) for p in outer]
    outer_simp = simplify_loop(outer_centered, min_dist=0.55)
    pts_ccw, tris = ear_clip_triangulate(outer_simp)

    holes: list[dict[str, Any]] = []
    if "pth" in layers:
        holes.extend(parse_excellon_drills(layers["pth"], plated=True))
    if "npth" in layers:
        holes.extend(parse_excellon_drills(layers["npth"], plated=False))

    b_maps = compile_gerber_face_pbr(
        layers.get("b_cu", ""),
        layers.get("b_mask", ""),
        layers.get("b_silk", ""),
        outer,
        cutouts,
        holes,
        (xmin, ymin, xmax, ymax),
        side="B",
        soldermask_rgb=soldermask_rgb,
        target_w=target_w,
    )
    f_maps = compile_gerber_face_pbr(
        layers.get("f_cu", ""),
        layers.get("f_mask", ""),
        layers.get("f_silk", ""),
        outer,
        cutouts,
        holes,
        (xmin, ymin, xmax, ymax),
        side="F",
        soldermask_rgb=soldermask_rgb,
        target_w=target_w,
    )

    b_maps["albedo"].save(out_assets_dir / "B_albedo.png", optimize=True)
    b_maps["mrha"].save(out_assets_dir / "B_mrha.png", optimize=True)
    f_maps["albedo"].save(out_assets_dir / "F_albedo.png", optimize=True)
    f_maps["mrha"].save(out_assets_dir / "F_mrha.png", optimize=True)
    for sk, mp in (("B", b_maps), ("F", f_maps)):
        for lk in ("cu", "mask", "silk"):
            mp[lk].save(stack_dir / f"{sk}_{lk}.png", optimize=True)

    mesh_data = {
        "width_mm": round(bw, 3),
        "height_mm": round(bh, 3),
        "thickness_mm": thickness_mm,
        "center_mm": [round(cx, 3), round(cy, 3)],
        "bbox_mm": [round(xmin, 3), round(ymin, 3), round(xmax, 3), round(ymax, 3)],
        "pts": [[round(p[0], 3), round(p[1], 3)] for p in pts_ccw],
        "tris": [[int(a), int(b), int(c)] for a, b, c in tris],
        "holes": [
            {
                "x": round(h["x"] - cx, 3),
                "y": round(h["y"] - cy, 3),
                "dia": round(h["dia"], 3),
                "plated": bool(h.get("plated", True)),
            }
            for h in holes
        ],
    }
    (out_assets_dir / "board_mesh.json").write_text(json.dumps(mesh_data), encoding="utf-8")
    return mesh_data
