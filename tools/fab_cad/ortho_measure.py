#!/usr/bin/env python3
"""Zero-Dependency Orthographic 3-View Analyzer & VISTA-CAD Deterministic Silhouette Judge (v0.8.4).

Implements the deterministic measurement & visual-verification core inspired by
VISTA-CAD (arXiv:2612.02631v1) and Ortho2CAD (arXiv:2607.08891v1):
  1. `analyze <ortho_sheet.png|jpg> [--outer-d 78.0] [--panels 3]`
     - Segments horizontal panels (FRONT | SIDE | TOP) on a white/light background,
       automatically ignoring small bottom text labels.
     - Audits cross-view consistency (Front H vs Side H, Front W vs Side W vs Top W).
     - Measures exact H/D aspect ratios, Top roundness, Side top-plane tilt angle (deg),
       bottom taper ratio, and exports a 16-slice scaled 2D `(r, z)` outer silhouette.
  2. `compare <ref_img> <cad_img> [--ref-grid 3x1 --ref-cell 1] [--cad-grid 2x2 --cad-cell 2]`
     - Deterministic Silhouette IoU + Boundary F1 Judge comparing a reference
       orthographic view against a CAD-rendered orthographic view (`dfm_gate.py --render`).
     - Eliminates VLM self-critique hallucination: accept CAD edits ONLY when
       deterministic Silhouette IoU improves.

100% pure Python stdlib (native PNG decoder via zlib/struct; uses macOS `sips`
if needed to convert JPG/WEBP to a temporary PNG).
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from typing import Any


# -------------------- Zero-Dependency PNG Decoder --------------------

def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def load_rgb_image(path: Path, max_dim: int = 900) -> tuple[int, int, bytearray]:
    """Load PNG (natively) or JPG/WEBP (via macOS `sips` fallback) as RGB bytearray.

    Optionally downsamples large images for fast pure-Python processing.
    """
    src = path
    tmp_png: Path | None = None
    if path.suffix.lower() != ".png":
        if shutil.which("sips"):
            tmp_dir = Path(tempfile.mkdtemp(prefix="ortho_"))
            tmp_png = tmp_dir / "conv.png"
            subprocess.run(
                ["sips", "-s", "format", "png", "-Z", str(max_dim), str(path), "--out", str(tmp_png)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            src = tmp_png
        else:
            raise RuntimeError(f"Pure-Python decoder requires PNG (got {path.suffix}); convert to PNG first.")

    try:
        data = src.read_bytes()
    finally:
        if tmp_png is not None:
            shutil.rmtree(tmp_png.parent, ignore_errors=True)

    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Invalid PNG signature: {path}")

    pos = 8
    width = height = bit_depth = color_type = interlace = 0
    idat = bytearray()
    palette: list[tuple[int, int, int]] = []
    while pos < len(data):
        length = struct.unpack_from(">I", data, pos)[0]
        ctype = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", chunk)
            if bit_depth != 8 or interlace != 0:
                raise ValueError(f"Unsupported PNG format (bit_depth={bit_depth}, interlace={interlace})")
        elif ctype == b"PLTE":
            for i in range(0, len(chunk), 3):
                palette.append((chunk[i], chunk[i + 1], chunk[i + 2]))
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break

    raw = zlib.decompress(bytes(idat))
    bpp_map = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
    bpp = bpp_map.get(color_type)
    if bpp is None:
        raise ValueError(f"Unsupported PNG color_type={color_type}")

    stride = width * bpp
    recon = bytearray(height * stride)
    in_off = 0
    for y in range(height):
        flt = raw[in_off]
        in_off += 1
        row_off = y * stride
        prev_off = (y - 1) * stride
        for x in range(stride):
            v = raw[in_off]
            in_off += 1
            a = recon[row_off + x - bpp] if x >= bpp else 0
            b = recon[prev_off + x] if y > 0 else 0
            c = recon[prev_off + x - bpp] if (x >= bpp and y > 0) else 0
            if flt == 0:
                recon[row_off + x] = v
            elif flt == 1:
                recon[row_off + x] = (v + a) & 0xFF
            elif flt == 2:
                recon[row_off + x] = (v + b) & 0xFF
            elif flt == 3:
                recon[row_off + x] = (v + ((a + b) >> 1)) & 0xFF
            elif flt == 4:
                recon[row_off + x] = (v + _paeth(a, b, c)) & 0xFF
            else:
                raise ValueError(f"Unknown PNG filter {flt}")

    # Downsample stride if image is huge (keeps pure-Python analysis <0.3s)
    step = max(1, int(math.ceil(max(width, height) / float(max_dim))))
    ow = (width + step - 1) // step
    oh = (height + step - 1) // step
    rgb = bytearray(ow * oh * 3)
    for oy in range(oh):
        sy = oy * step
        srow = sy * stride
        drow = oy * ow * 3
        for ox in range(ow):
            sx = ox * step
            so = srow + sx * bpp
            do = drow + ox * 3
            if color_type == 2:
                rgb[do] = recon[so]; rgb[do + 1] = recon[so + 1]; rgb[do + 2] = recon[so + 2]
            elif color_type == 6:
                a = recon[so + 3] / 255.0
                rgb[do] = int(recon[so] * a + 255 * (1.0 - a))
                rgb[do + 1] = int(recon[so + 1] * a + 255 * (1.0 - a))
                rgb[do + 2] = int(recon[so + 2] * a + 255 * (1.0 - a))
            elif color_type == 0:
                g = recon[so]
                rgb[do] = rgb[do + 1] = rgb[do + 2] = g
            elif color_type == 4:
                g = recon[so]; a = recon[so + 1] / 255.0
                v = int(g * a + 255 * (1.0 - a))
                rgb[do] = rgb[do + 1] = rgb[do + 2] = v
            elif color_type == 3:
                pr, pg, pb = palette[recon[so]]
                rgb[do] = pr; rgb[do + 1] = pg; rgb[do + 2] = pb
    return ow, oh, rgb


# -------------------- Foreground Masking & Panel Extraction --------------------

def _crop_cell(w: int, h: int, rgb: bytearray, cols: int, rows: int, cell_idx: int) -> tuple[int, int, bytearray]:
    """Crop a single cell from a `cols x rows` grid (0-indexed row-major), trimming 3px border."""
    cw = w // cols
    ch = h // rows
    r = cell_idx // cols
    c = cell_idx % cols
    margin = 3
    x0 = min(w - 1, c * cw + margin)
    x1 = max(x0 + 1, (c + 1) * cw - margin)
    y0 = min(h - 1, r * ch + margin)
    y1 = max(y0 + 1, (r + 1) * ch - margin)
    nw, nh = x1 - x0, y1 - y0
    out = bytearray(nw * nh * 3)
    for y in range(nh):
        so = ((y0 + y) * w + x0) * 3
        do = y * nw * 3
        out[do : do + nw * 3] = rgb[so : so + nw * 3]
    return nw, nh, out


def _extract_main_mask(w: int, h: int, rgb: bytearray, bg_thresh: int = 22) -> tuple[bytearray, tuple[int, int, int, int]]:
    """Segment the primary foreground object from background, ignoring small text labels."""
    # Sample 4 corners to estimate background color (handles both pure white #FFF and warm beige #F4F0E8)
    corners = [(2, 2), (w - 3, 2), (2, h - 3), (w - 3, h - 3)]
    br = sum(rgb[(y * w + x) * 3] for x, y in corners) // 4
    bg = sum(rgb[(y * w + x) * 3 + 1] for x, y in corners) // 4
    bb = sum(rgb[(y * w + x) * 3 + 2] for x, y in corners) // 4

    mask = bytearray(w * h)
    row_counts = [0] * h
    for y in range(h):
        ro = y * w * 3
        mo = y * w
        cnt = 0
        for x in range(w):
            o = ro + x * 3
            diff = abs(rgb[o] - br) + abs(rgb[o + 1] - bg) + abs(rgb[o + 2] - bb)
            if diff > bg_thresh * 3:
                mask[mo + x] = 1
                cnt += 1
        row_counts[y] = cnt

    # Keep only the largest contiguous vertical band with meaningful width (drops FRONT/SIDE/TOP labels)
    min_row_px = max(3, int(w * 0.03))
    bands: list[tuple[int, int, int]] = []  # (pixel_sum, y0, y1)
    y = 0
    while y < h:
        if row_counts[y] >= min_row_px:
            y0 = y
            total = 0
            while y < h and row_counts[y] >= min_row_px:
                total += row_counts[y]
                y += 1
            bands.append((total, y0, y - 1))
        else:
            y += 1

    if not bands:
        return mask, (0, 0, 0, 0)

    _, by0, by1 = max(bands, key=lambda b: b[0])
    # Zero out rows outside the main object band
    for ry in range(h):
        if ry < by0 or ry > by1:
            mo = ry * w
            for x in range(w):
                mask[mo + x] = 0

    bx0, bx1 = w, -1
    for ry in range(by0, by1 + 1):
        mo = ry * w
        for x in range(w):
            if mask[mo + x]:
                if x < bx0: bx0 = x
                if x > bx1: bx1 = x
    if bx1 < bx0:
        return mask, (0, 0, 0, 0)
    return mask, (bx0, by0, bx1, by1)


def _measure_panel(w: int, h: int, rgb: bytearray, outer_d_mm: float | None = None) -> dict[str, Any]:
    mask, (x0, y0, x1, y1) = _extract_main_mask(w, h, rgb)
    bw = max(1, x1 - x0 + 1)
    bh = max(1, y1 - y0 + 1)

    # Bottom taper ratio: compare width at bottom 8% vs max width
    y_bot = max(y0, y1 - max(1, int(bh * 0.06)))
    bot_xs = [x for x in range(x0, x1 + 1) if mask[y_bot * w + x]]
    bot_w = (max(bot_xs) - min(bot_xs) + 1) if bot_xs else bw
    taper_ratio = round(bot_w / bw, 3)

    # Top contour tilt angle (linear regression across middle 70% of horizontal span)
    tx0 = x0 + int(bw * 0.15)
    tx1 = x1 - int(bw * 0.15)
    top_pts: list[tuple[float, float]] = []
    for x in range(tx0, tx1 + 1):
        for y in range(y0, y1 + 1):
            if mask[y * w + x]:
                top_pts.append((float(x), float(y1 - y)))  # z upward
                break
    tilt_deg = 0.0
    if len(top_pts) >= 5:
        mx = sum(p[0] for p in top_pts) / len(top_pts)
        mz = sum(p[1] for p in top_pts) / len(top_pts)
        num = sum((p[0] - mx) * (p[1] - mz) for p in top_pts)
        den = sum((p[0] - mx) ** 2 for p in top_pts)
        if den > 1e-6:
            tilt_deg = round(abs(math.degrees(math.atan(num / den))), 1)

    # Extract 16-slice symmetric outer half-profile (r, z) in mm if outer_d_mm is given
    profile_rz: list[list[float]] = []
    if outer_d_mm is not None and outer_d_mm > 0:
        mm_per_px = outer_d_mm / bw
        for i in range(16):
            frac = i / 15.0
            sy = int(round(y1 - frac * (bh - 1)))
            xs = [x for x in range(x0, x1 + 1) if mask[sy * w + x]]
            if xs:
                slice_w = max(xs) - min(xs) + 1
                profile_rz.append([round((slice_w * 0.5) * mm_per_px, 2), round(frac * bh * mm_per_px, 2)])

    res: dict[str, Any] = {
        "bbox_px": [x0, y0, x1, y1],
        "width_px": bw,
        "height_px": bh,
        "hd_ratio": round(bh / bw, 3),
        "bottom_taper_ratio": taper_ratio,
        "top_slope_deg": tilt_deg,
    }
    if profile_rz:
        res["estimated_height_mm"] = round(bh * (outer_d_mm / bw), 2)
        res["outer_profile_rz_mm"] = profile_rz
    return res


def cmd_analyze(args: argparse.Namespace) -> int:
    img_path = Path(args.image)
    w, h, rgb = load_rgb_image(img_path, max_dim=900)
    panels = args.panels
    labels = ["front", "side", "top"] if panels == 3 else [f"panel_{i}" for i in range(panels)]

    measured: dict[str, Any] = {}
    for i, lbl in enumerate(labels):
        cw, ch, crgb = _crop_cell(w, h, rgb, panels, 1, i)
        measured[lbl] = _measure_panel(cw, ch, crgb, outer_d_mm=args.outer_d)

    consistency: dict[str, Any] = {}
    status = "PASS"
    if panels == 3:
        fw, fh = measured["front"]["width_px"], measured["front"]["height_px"]
        sw, sh = measured["side"]["width_px"], measured["side"]["height_px"]
        tw, th = measured["top"]["width_px"], measured["top"]["height_px"]
        h_err = round(abs(fh - sh) / max(1.0, (fh + sh) * 0.5) * 100.0, 1)
        w_fs_err = round(abs(fw - sw) / max(1.0, (fw + sw) * 0.5) * 100.0, 1)
        w_ft_err = round(abs(fw - tw) / max(1.0, (fw + tw) * 0.5) * 100.0, 1)
        top_roundness = round(th / max(1.0, tw), 3)
        consistency = {
            "front_vs_side_height_err_pct": h_err,
            "front_vs_side_width_err_pct": w_fs_err,
            "front_vs_top_width_err_pct": w_ft_err,
            "top_roundness_ratio": top_roundness,
        }
        if h_err > 12.0 or w_fs_err > 12.0:
            status = "WARN_INCONSISTENT_ORTHO"

    out = {
        "status": status,
        "image": str(img_path),
        "target_outer_diameter_mm": args.outer_d,
        "cross_view_consistency": consistency,
        "views": measured,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


# -------------------- VISTA-CAD Deterministic Silhouette Judge --------------------

def _normalize_mask(mask: bytearray, w: int, h: int, bbox: tuple[int, int, int, int], size: int = 128) -> bytearray:
    """Place foreground mask into a `size x size` canonical frame preserving aspect ratio (bottom-centered)."""
    x0, y0, x1, y1 = bbox
    bw = max(1, x1 - x0 + 1)
    bh = max(1, y1 - y0 + 1)
    scale = (size - 8) / float(max(bw, bh))
    nw = max(1, int(round(bw * scale)))
    nh = max(1, int(round(bh * scale)))
    ox = (size - nw) // 2
    oy = (size - 4) - nh  # bottom-aligned to build plate

    out = bytearray(size * size)
    for dy in range(nh):
        sy = y0 + min(bh - 1, int(dy / scale))
        for dx in range(nw):
            sx = x0 + min(bw - 1, int(dx / scale))
            if mask[sy * w + sx]:
                out[(oy + dy) * size + (ox + dx)] = 1
    return out


def _mask_edges(norm: bytearray, size: int = 128) -> set[tuple[int, int]]:
    edges: set[tuple[int, int]] = set()
    for y in range(1, size - 1):
        ro = y * size
        for x in range(1, size - 1):
            if norm[ro + x]:
                if not (norm[ro + x - 1] and norm[ro + x + 1] and norm[ro - size + x] and norm[ro + size + x]):
                    edges.add((x, y))
    return edges


def _parse_grid(spec: str) -> tuple[int, int]:
    parts = spec.lower().split("x")
    return int(parts[0]), int(parts[1])


def _flip_mask_h(norm: bytearray, size: int = 128) -> bytearray:
    out = bytearray(size * size)
    for y in range(size):
        ro = y * size
        for x in range(size):
            out[ro + (size - 1 - x)] = norm[ro + x]
    return out


def _score_masks(rn: bytearray, cn: bytearray, size: int = 128) -> tuple[float, float]:
    inter = sum(1 for i in range(size * size) if rn[i] and cn[i])
    union = sum(1 for i in range(size * size) if rn[i] or cn[i])
    iou = round(inter / max(1, union), 4)

    re = _mask_edges(rn, size)
    ce = _mask_edges(cn, size)
    tol = 2
    r_hit = sum(1 for (x, y) in re if any((x + dx, y + dy) in ce for dx in range(-tol, tol + 1) for dy in range(-tol, tol + 1)))
    c_hit = sum(1 for (x, y) in ce if any((x + dx, y + dy) in re for dx in range(-tol, tol + 1) for dy in range(-tol, tol + 1)))
    prec = c_hit / max(1, len(ce))
    rec = r_hit / max(1, len(re))
    edge_f1 = round(2 * prec * rec / max(1e-6, prec + rec), 4)
    return iou, edge_f1


def cmd_compare(args: argparse.Namespace) -> int:
    rw, rh, rrgb = load_rgb_image(Path(args.ref_image), max_dim=900)
    cw, ch, crgb = load_rgb_image(Path(args.cad_image), max_dim=900)

    rcols, rrows = _parse_grid(args.ref_grid)
    ccols, crows = _parse_grid(args.cad_grid)
    rw, rh, rrgb = _crop_cell(rw, rh, rrgb, rcols, rrows, args.ref_cell)
    cw, ch, crgb = _crop_cell(cw, ch, crgb, ccols, crows, args.cad_cell)

    rmask, rbox = _extract_main_mask(rw, rh, rrgb)
    cmask, cbox = _extract_main_mask(cw, ch, crgb)

    size = 128
    rn = _normalize_mask(rmask, rw, rh, rbox, size=size)
    cn = _normalize_mask(cmask, cw, ch, cbox, size=size)

    iou, edge_f1 = _score_masks(rn, cn, size)
    flipped = False
    if not getattr(args, "no_auto_flip", False):
        cn_flip = _flip_mask_h(cn, size)
        iou_f, f1_f = _score_masks(rn, cn_flip, size)
        if iou_f > iou + 1e-4:
            iou, edge_f1 = iou_f, f1_f
            flipped = True

    hd_ref = round((rbox[3] - rbox[1] + 1) / max(1, rbox[2] - rbox[0] + 1), 3)
    hd_cad = round((cbox[3] - cbox[1] + 1) / max(1, cbox[2] - cbox[0] + 1), 3)
    hd_err = round(abs(hd_cad - hd_ref), 3)

    if iou >= 0.85 and hd_err <= 0.06:
        verdict = "PASS"
    elif iou >= 0.72:
        verdict = "NEEDS_REFINEMENT"
    else:
        verdict = "REJECT"

    out = {
        "verdict": verdict,
        "silhouette_iou": iou,
        "boundary_f1_at_2px": edge_f1,
        "horizontally_flipped": flipped,
        "hd_ratio_ref": hd_ref,
        "hd_ratio_cad": hd_cad,
        "hd_error": hd_err,
        "ref_bbox_px": list(rbox),
        "cad_bbox_px": list(cbox),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if verdict == "PASS" else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Orthographic 3-View Analyzer & VISTA-CAD Silhouette Judge (v0.8.5)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    pa = sub.add_parser("analyze", help="Measure proportions, tilt, taper & 2D contour from a 3-view ortho sheet")
    pa.add_argument("image", help="Path to orthographic 3-view PNG/JPG sheet")
    pa.add_argument("--panels", type=int, default=3, help="Number of horizontal panels (default: 3 = FRONT|SIDE|TOP)")
    pa.add_argument("--outer-d", type=float, default=None, help="Target outer diameter in mm for scaled (r,z) export")

    pc = sub.add_parser("compare", help="VISTA-CAD deterministic Silhouette IoU & Boundary F1 judge")
    pc.add_argument("ref_image", help="Reference orthographic sheet or cropped view PNG/JPG")
    pc.add_argument("cad_image", help="CAD-rendered multi-view or cropped view PNG/JPG (e.g. dfm-multiview.png)")
    pc.add_argument("--ref-grid", default="3x1", help="Cols x Rows of ref_image (default: 3x1)")
    pc.add_argument("--ref-cell", type=int, default=1, help="0-indexed cell in ref_image (default: 1 = SIDE)")
    pc.add_argument("--cad-grid", default="2x2", help="Cols x Rows of cad_image (default: 2x2 for dfm-multiview.png)")
    pc.add_argument("--cad-cell", type=int, default=2, help="0-indexed cell in cad_image (default: 2 = Side in 2x2)")
    pc.add_argument("--no-auto-flip", action="store_true", help="Disable automatic horizontal mirror-flip matching")

    args = ap.parse_args()
    if args.cmd == "analyze":
        return cmd_analyze(args)
    return cmd_compare(args)


if __name__ == "__main__":
    sys.exit(main())
