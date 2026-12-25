#!/usr/bin/env python3
"""Stage 1 -> Stage 3 Parametric Massing Shell Engine with 3-Tier Auto-Fallback.

Enforces the Edit-not-Rewrite contract between Stage 1 concept massing
(`design/massing-spec.json`) and Stage 3 printable clamshell enclosures:
  - Tier 1 (`build123d`): OpenCASCADE B-Rep kernel — real edge fillets/chamfers,
    low-poly accurate STL, and industrial `.step` export.
  - Tier 2 (`manifold3d`): Exact 2-manifold mesh CSG — ultra-fast (~0.03s),
    ~3k triangles, guaranteed watertight when OCCT is not installed.
  - Tier 3 (`sdf`): Pure-Python + NumPy analytical SDF + Kuhn Marching Tetrahedra
    — zero external dependencies, always available as guaranteed fallback.

Usage:
    python3 tools/fab_cad/massing_shell_engine.py design/massing-spec.json --out-dir design/exports
    python3 tools/fab_cad/massing_shell_engine.py design/massing-spec.json --out-dir design/exports --backend auto
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from pathlib import Path
from typing import Any

import numpy as np

from tools.fab_cad.organic_shell import (
    marching_tetrahedra,
    sd_elliptical_cylinder,
    sd_peaked_cutout_x,
    sd_peaked_cutout_y,
    sd_rounded_box,
    sd_teardrop_cutout_y,
    write_binary_stl,
)

try:
    import build123d as _b3d  # type: ignore

    HAS_BUILD123D = True
except Exception:
    _b3d = None  # type: ignore
    HAS_BUILD123D = False

try:
    import manifold3d as _m3d  # type: ignore

    HAS_MANIFOLD3D = True
except Exception:
    _m3d = None  # type: ignore
    HAS_MANIFOLD3D = False

ALLOWED_SHAPES = {"elliptical_cylinder", "cylinder", "rounded_box", "chamfered_box", "tapered_cylinder"}
ALLOWED_BACKENDS = ("auto", "build123d", "manifold3d", "sdf")


def detect_available_backends() -> dict[str, bool]:
    """Return runtime availability of each geometry backend."""
    return {
        "build123d": HAS_BUILD123D,
        "manifold3d": HAS_MANIFOLD3D,
        "sdf": True,
    }


def resolve_backend(requested: str = "auto") -> tuple[str, list[str]]:
    """Resolve requested backend into `(chosen_backend, fallback_chain)`."""
    req = requested.lower().strip()
    if req not in ALLOWED_BACKENDS:
        raise ValueError(f"Unknown backend '{requested}'. Allowed: {ALLOWED_BACKENDS}")
    avail = detect_available_backends()
    if req == "auto":
        chain: list[str] = []
        for cand in ("build123d", "manifold3d", "sdf"):
            if avail[cand]:
                return cand, chain
            chain.append(f"{cand}:unavailable")
        return "sdf", chain
    if not avail[req]:
        raise RuntimeError(f"Requested backend '{req}' is not installed in this Python environment.")
    return req, []


def validate_massing_spec(spec: dict[str, Any]) -> list[str]:
    """Validate a `massing-spec.json` dict; return list of error strings."""
    errors: list[str] = []
    if not isinstance(spec, dict):
        return ["massing-spec must be a JSON object"]

    for tier_key in ("lower", "upper"):
        tier = spec.get(tier_key)
        if not isinstance(tier, dict):
            errors.append(f"Missing required '{tier_key}' tier object")
            continue
        shape = str(tier.get("shape", "elliptical_cylinder")).lower()
        if shape not in ALLOWED_SHAPES:
            errors.append(f"'{tier_key}.shape'='{shape}' not in {sorted(ALLOWED_SHAPES)}")
        for dim in ("width_mm", "depth_mm", "z_min_mm", "z_max_mm"):
            if dim not in tier:
                errors.append(f"Missing '{tier_key}.{dim}'")
        if "z_min_mm" in tier and "z_max_mm" in tier:
            if float(tier["z_max_mm"]) <= float(tier["z_min_mm"]):
                errors.append(f"'{tier_key}.z_max_mm' must be > z_min_mm")

    wall = float(spec.get("wall_mm", 3.0))
    if wall < 1.6:
        errors.append(f"wall_mm={wall} is below safe FDM shell minimum (1.6 mm)")
    return errors


def _spec_hash(spec: dict[str, Any]) -> str:
    raw = json.dumps(spec, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:12]


def _chamfered_rect_poly_2d(width: float, depth: float, chamfer_mm: float) -> list[tuple[float, float]]:
    hw, hd = width * 0.5, depth * 0.5
    c = max(0.2, min(chamfer_mm, 0.45 * min(width, depth)))
    return [
        (-hw + c, -hd),
        (hw - c, -hd),
        (hw, -hd + c),
        (hw, hd - c),
        (hw - c, hd),
        (-hw + c, hd),
        (-hw, hd - c),
        (-hw, -hd + c),
    ]


def _taper_top_dims(tier: dict[str, Any], inset: float = 0.0) -> tuple[float, float]:
    w = float(tier["width_mm"])
    d = float(tier["depth_mm"])
    scale = float(tier.get("top_scale", 0.78))
    tw = float(tier.get("top_width_mm", w * scale))
    td = float(tier.get("top_depth_mm", d * scale))
    return max(2.0, tw - 2.0 * inset), max(2.0, td - 2.0 * inset)


def _peaked_poly_2d(width: float, z0: float, side_h: float) -> list[tuple[float, float]]:
    hw = width * 0.5
    return [
        (-hw, z0),
        (hw, z0),
        (hw, z0 + side_h),
        (0.0, z0 + side_h + hw),
        (-hw, z0 + side_h),
    ]


def _teardrop_poly_2d(radius: float, zc: float, step_deg: int = 12) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for deg in range(-225, 46, step_deg):
        rad = math.radians(deg)
        pts.append((radius * math.cos(rad), zc + radius * math.sin(rad)))
    pts.append((0.0, zc + radius * math.sqrt(2.0)))
    return pts


# ---------------------------------------------------------------------------
# Tier 1: build123d (OCCT B-Rep + STEP export + safe fillet fallback)
# ---------------------------------------------------------------------------

def _build_with_build123d(spec: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    from build123d import (
        Axis,
        BuildPart,
        BuildSketch,
        Circle,
        Ellipse,
        Locations,
        Mode,
        Plane,
        Polygon,
        Rectangle,
        RectangleRounded,
        chamfer,
        export_step,
        export_stl,
        extrude,
        fillet,
        loft,
    )

    t0 = time.perf_counter()
    wall = float(spec.get("wall_mm", 3.0))
    lower = spec["lower"]
    upper = spec["upper"]
    posts = spec.get("posts") or []
    cutouts = spec.get("cutouts") or []
    notes: list[str] = []

    def _add_tier_sketch(tier: dict[str, Any], inset: float = 0.0) -> None:
        shape = str(tier.get("shape", "elliptical_cylinder")).lower()
        w = max(2.0, float(tier["width_mm"]) - 2.0 * inset)
        d = max(2.0, float(tier["depth_mm"]) - 2.0 * inset)
        if shape == "elliptical_cylinder":
            Ellipse(w * 0.5, d * 0.5)
        elif shape == "cylinder":
            Circle(min(w, d) * 0.5)
        elif shape == "chamfered_box":
            ch = max(0.5, float(tier.get("chamfer_mm", 8.0)) - inset * 0.4142)
            Polygon(*_chamfered_rect_poly_2d(w, d, ch), align=None)
        else:
            cr = max(0.5, float(tier.get("corner_radius_mm", 6.0)) - inset)
            cr = min(cr, 0.45 * min(w, d))
            RectangleRounded(w, d, cr)

    def _add_tier_solid(tier: dict[str, Any], z0: float, z1: float, inset: float = 0.0, mode: Any = Mode.ADD) -> None:
        shape = str(tier.get("shape", "elliptical_cylinder")).lower()
        if shape == "tapered_cylinder":
            tz0, tz1 = float(tier["z_min_mm"]), float(tier["z_max_mm"])
            th = max(tz1 - tz0, 1e-6)
            bw0, bd0 = max(2.0, float(tier["width_mm"]) - 2.0 * inset), max(2.0, float(tier["depth_mm"]) - 2.0 * inset)
            tw0, td0 = _taper_top_dims(tier, inset=inset)
            t0_f = (z0 - tz0) / th
            t1_f = (z1 - tz0) / th
            w0 = max(2.0, bw0 + (tw0 - bw0) * t0_f)
            d0 = max(2.0, bd0 + (td0 - bd0) * t0_f)
            w1 = max(2.0, bw0 + (tw0 - bw0) * t1_f)
            d1 = max(2.0, bd0 + (td0 - bd0) * t1_f)
            with BuildSketch(Plane.XY.offset(z0)) as sk0:
                Ellipse(w0 * 0.5, d0 * 0.5)
            with BuildSketch(Plane.XY.offset(z1)) as sk1:
                Ellipse(w1 * 0.5, d1 * 0.5)
            loft([sk0.sketch, sk1.sketch], mode=mode)
            return
        with BuildSketch(Plane.XY.offset(z0)) as sk:
            _add_tier_sketch(tier, inset=inset)
        extrude(sk.sketch, amount=z1 - z0, mode=mode)

    def _safe_edge_op(part_ctx: Any, z_target: float, kind: str, size: float) -> None:
        if size <= 0.05:
            return
        edges = part_ctx.edges().filter_by_position(Axis.Z, z_target - 0.15, z_target + 0.15)
        if not edges:
            return
        for factor in (1.0, 0.65, 0.4):
            val = round(size * factor, 3)
            try:
                if kind == "fillet":
                    fillet(edges, radius=val)
                else:
                    chamfer(edges, length=val)
                if factor < 1.0:
                    notes.append(f"OCCT {kind} clamped from {size}mm to {val}mm at Z={z_target}")
                return
            except Exception:
                continue
        notes.append(f"OCCT {kind} skipped at Z={z_target} (geometry constraint)")

    lz0, lz1 = float(lower["z_min_mm"]), float(lower["z_max_mm"])
    uz0, uz1 = float(upper["z_min_mm"]), float(upper["z_max_mm"])
    max_xy = max(float(lower["width_mm"]), float(lower["depth_mm"])) * 0.65

    # --- LOWER SHELL ---
    with BuildPart() as lower_bp:
        _add_tier_solid(lower, lz0, lz1, inset=0.0, mode=Mode.ADD)
        _safe_edge_op(lower_bp, lz0, "chamfer", float(lower.get("bottom_chamfer_mm", 1.2)))
        _add_tier_solid(lower, lz0 + wall, lz1 + 2.0, inset=wall, mode=Mode.SUBTRACT)

        for p in posts:
            px, py = float(p["x_mm"]), float(p["y_mm"])
            pr = float(p.get("outer_radius_mm", 3.2))
            pz1 = float(p.get("z_top_mm", lz0 + wall + 8.0))
            br = float(p.get("bore_radius_mm", 1.6))
            bd = float(p.get("bore_depth_mm", 3.4))
            with BuildSketch(Plane.XY.offset(lz0 + wall - 0.5)):
                with Locations((px, py)):
                    Circle(pr)
            extrude(amount=max(0.5, pz1 - (lz0 + wall - 0.5)))
            if br > 0.0 and bd > 0.0:
                with BuildSketch(Plane.XY.offset(pz1)):
                    with Locations((px, py)):
                        Circle(br)
                extrude(amount=-bd, mode=Mode.SUBTRACT)

        for c in cutouts:
            if c.get("part", "lower") != "lower":
                continue
            ctype = str(c["type"]).lower()
            face = str(c.get("face", "-y")).lower()
            depth = max_xy
            if face in ("-y", "+y"):
                sign = 1.0 if face == "-y" else -1.0
                off = sign * (float(lower["depth_mm"]) * 0.25)
                amt = sign * depth
                with BuildSketch(Plane.XZ.offset(off)):
                    if ctype == "u_slot":
                        cx = float(c.get("x_mm", 0.0))
                        cw = float(c["width_mm"])
                        z0 = float(c["z_min_mm"])
                        z1 = float(c.get("z_max_mm", lz1 + 1.0))
                        with Locations((cx, 0.5 * (z0 + z1))):
                            Rectangle(cw, z1 - z0)
                    elif ctype == "peaked_rect":
                        cx = float(c.get("x_mm", 0.0))
                        pts = [(px + cx, pz) for px, pz in _peaked_poly_2d(
                            float(c["width_mm"]), float(c["z_min_mm"]), float(c["side_height_mm"])
                        )]
                        Polygon(*pts, align=None)
                    elif ctype == "teardrop":
                        cx = float(c.get("x_mm", 0.0))
                        pts = [(px + cx, pz) for px, pz in _teardrop_poly_2d(
                            float(c["radius_mm"]), float(c["z_center_mm"])
                        )]
                        Polygon(*pts, align=None)
                extrude(amount=amt, mode=Mode.SUBTRACT)
            elif face in ("-x", "+x"):
                sign = -1.0 if face == "-x" else 1.0
                off = sign * (float(lower["width_mm"]) * 0.25)
                amt = sign * depth
                with BuildSketch(Plane.YZ.offset(off)):
                    if ctype == "u_slot":
                        cy = float(c.get("y_mm", 0.0))
                        cw = float(c["width_mm"])
                        z0 = float(c["z_min_mm"])
                        z1 = float(c.get("z_max_mm", lz1 + 1.0))
                        with Locations((cy, 0.5 * (z0 + z1))):
                            Rectangle(cw, z1 - z0)
                    elif ctype == "peaked_rect":
                        cy = float(c.get("y_mm", 0.0))
                        pts = [(py + cy, pz) for py, pz in _peaked_poly_2d(
                            float(c["width_mm"]), float(c["z_min_mm"]), float(c["side_height_mm"])
                        )]
                        Polygon(*pts, align=None)
                    elif ctype == "teardrop":
                        cy = float(c.get("y_mm", 0.0))
                        pts = [(py + cy, pz) for py, pz in _teardrop_poly_2d(
                            float(c["radius_mm"]), float(c["z_center_mm"])
                        )]
                        Polygon(*pts, align=None)
                extrude(amount=amt, mode=Mode.SUBTRACT)

    # --- UPPER SHELL ---
    with BuildPart() as upper_bp:
        _add_tier_solid(upper, uz0, uz1, inset=0.0, mode=Mode.ADD)
        _safe_edge_op(upper_bp, uz1, "fillet", float(upper.get("top_fillet_mm", 2.5)))
        _add_tier_solid(upper, uz0 - 1.0, uz1 - wall, inset=wall, mode=Mode.SUBTRACT)

        for c in cutouts:
            if c.get("part") != "upper":
                continue
            if str(c["type"]).lower() == "top_bore":
                with BuildSketch(Plane.XY.offset(uz1 + 1.0)):
                    with Locations((float(c.get("x_mm", 0.0)), float(c.get("y_mm", 0.0)))):
                        Circle(float(c["radius_mm"]))
                extrude(amount=-(wall + 3.0), mode=Mode.SUBTRACT)

    out_dir.mkdir(parents=True, exist_ok=True)
    stl_l = out_dir / "shell-lower.stl"
    stl_u = out_dir / "shell-upper.stl"
    step_l = out_dir / "shell-lower.step"
    step_u = out_dir / "shell-upper.step"
    export_stl(lower_bp.part, str(stl_l), tolerance=0.05, angular_tolerance=0.15)
    export_stl(upper_bp.part, str(stl_u), tolerance=0.05, angular_tolerance=0.15)
    export_step(lower_bp.part, str(step_l))
    export_step(upper_bp.part, str(step_u))
    dt = time.perf_counter() - t0
    return {
        "engine": "build123d",
        "build_sec": round(dt, 3),
        "stl_paths": {"lower": str(stl_l), "upper": str(stl_u)},
        "step_paths": {"lower": str(step_l), "upper": str(step_u)},
        "notes": notes,
    }


# ---------------------------------------------------------------------------
# Tier 2: manifold3d Exact Mesh CSG
# ---------------------------------------------------------------------------

def _build_with_manifold3d(spec: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    import manifold3d as m3d

    t0 = time.perf_counter()
    wall = float(spec.get("wall_mm", 3.0))
    lower = spec["lower"]
    upper = spec["upper"]
    posts = spec.get("posts") or []
    cutouts = spec.get("cutouts") or []
    segs = 96

    def _rounded_rect_poly(w: float, d: float, r: float) -> list[list[float]]:
        r = max(0.2, min(r, 0.45 * min(w, d)))
        hw, hd = w * 0.5 - r, d * 0.5 - r
        pts: list[list[float]] = []
        for cx, cy, a0 in ((hw, hd, 0), (-hw, hd, 90), (-hw, -hd, 180), (hw, -hd, 270)):
            for k in range(9):
                ang = math.radians(a0 + k * 10.0)
                pts.append([cx + r * math.cos(ang), cy + r * math.sin(ang)])
        return pts

    def _make_tier_solid(tier: dict[str, Any], z0: float, z1: float, inset: float = 0.0, top_chamfer: float = 0.0) -> Any:
        shape = str(tier.get("shape", "elliptical_cylinder")).lower()
        w = max(2.0, float(tier["width_mm"]) - 2.0 * inset)
        d = max(2.0, float(tier["depth_mm"]) - 2.0 * inset)
        h = max(0.5, z1 - z0)
        if shape == "elliptical_cylinder":
            if top_chamfer > 0.1 and h > top_chamfer + 0.5:
                base = m3d.Manifold.cylinder(h - top_chamfer, 1.0, 1.0, segs).scale([w * 0.5, d * 0.5, 1.0]).translate([0, 0, z0])
                ratio = max(0.5, (w * 0.5 - top_chamfer) / (w * 0.5))
                cap = m3d.Manifold.cylinder(top_chamfer, 1.0, ratio, segs).scale([w * 0.5, d * 0.5, 1.0]).translate([0, 0, z1 - top_chamfer])
                return base + cap
            return m3d.Manifold.cylinder(h, 1.0, 1.0, segs).scale([w * 0.5, d * 0.5, 1.0]).translate([0, 0, z0])
        if shape == "cylinder":
            rad = min(w, d) * 0.5
            if top_chamfer > 0.1 and h > top_chamfer + 0.5:
                base = m3d.Manifold.cylinder(h - top_chamfer, rad, rad, segs).translate([0, 0, z0])
                cap = m3d.Manifold.cylinder(top_chamfer, rad, max(1.0, rad - top_chamfer), segs).translate([0, 0, z1 - top_chamfer])
                return base + cap
            return m3d.Manifold.cylinder(h, rad, rad, segs).translate([0, 0, z0])
        if shape == "tapered_cylinder":
            tz0, tz1 = float(tier["z_min_mm"]), float(tier["z_max_mm"])
            th = max(tz1 - tz0, 1e-6)
            tw0, td0 = _taper_top_dims(tier, inset=inset)
            t0_f = (z0 - tz0) / th
            t1_f = (z1 - tz0) / th
            w0 = max(2.0, w + (tw0 - w) * t0_f)
            d0 = max(2.0, d + (td0 - d) * t0_f)
            w1 = max(2.0, w + (tw0 - w) * t1_f)
            d1 = max(2.0, d + (td0 - d) * t1_f)
            cs = m3d.CrossSection.circle(1.0, segs)
            return m3d.Manifold.extrude(cs, h, scale_top=(w1 / w0, d1 / d0)).scale([w0 * 0.5, d0 * 0.5, 1.0]).translate([0, 0, z0])
        if shape == "chamfered_box":
            ch = max(0.5, float(tier.get("chamfer_mm", 8.0)) - inset * 0.4142)
            cs = m3d.CrossSection([[list(pt) for pt in _chamfered_rect_poly_2d(w, d, ch)]])
            return m3d.Manifold.extrude(cs, h).translate([0, 0, z0])
        cr = max(0.5, float(tier.get("corner_radius_mm", 6.0)) - inset)
        cs = m3d.CrossSection([_rounded_rect_poly(w, d, cr)])
        return m3d.Manifold.extrude(cs, h).translate([0, 0, z0])

    lz0, lz1 = float(lower["z_min_mm"]), float(lower["z_max_mm"])
    uz0, uz1 = float(upper["z_min_mm"]), float(upper["z_max_mm"])

    lower_m = _make_tier_solid(lower, lz0, lz1, inset=0.0) - _make_tier_solid(lower, lz0 + wall, lz1 + 2.0, inset=wall)

    for p in posts:
        px, py = float(p["x_mm"]), float(p["y_mm"])
        pr = float(p.get("outer_radius_mm", 3.2))
        pz1 = float(p.get("z_top_mm", lz0 + wall + 8.0))
        br = float(p.get("bore_radius_mm", 1.6))
        bd = float(p.get("bore_depth_mm", 3.4))
        post = m3d.Manifold.cylinder(pz1 - lz0, pr, pr, 32).translate([px, py, lz0])
        lower_m = lower_m + post
        if br > 0.0 and bd > 0.0:
            bore = m3d.Manifold.cylinder(bd + 1.0, br, br, 24).translate([px, py, pz1 - bd])
            lower_m = lower_m - bore

    span_y = float(lower["depth_mm"]) * 0.65
    span_x = float(lower["width_mm"]) * 0.65
    for c in cutouts:
        if c.get("part", "lower") != "lower":
            continue
        ctype = str(c["type"]).lower()
        face = str(c.get("face", "-y")).lower()
        if face in ("-y", "+y"):
            y0, y1 = (-span_y, -float(lower["depth_mm"]) * 0.2) if face == "-y" else (float(lower["depth_mm"]) * 0.2, span_y)
            cx = float(c.get("x_mm", 0.0))
            if ctype == "u_slot":
                z0 = float(c["z_min_mm"])
                z1 = float(c.get("z_max_mm", lz1 + 1.0))
                cut = m3d.Manifold.cube([float(c["width_mm"]), y1 - y0, z1 - z0], center=True).translate(
                    [cx, 0.5 * (y0 + y1), 0.5 * (z0 + z1)]
                )
            elif ctype == "peaked_rect":
                cs = m3d.CrossSection([[list(pt) for pt in _peaked_poly_2d(float(c["width_mm"]), float(c["z_min_mm"]), float(c["side_height_mm"]))]])
                cut = m3d.Manifold.extrude(cs, y1 - y0).rotate([90.0, 0.0, 0.0]).translate([cx, y1, 0.0])
            elif ctype == "teardrop":
                cs = m3d.CrossSection([[list(pt) for pt in _teardrop_poly_2d(float(c["radius_mm"]), float(c["z_center_mm"]))]])
                cut = m3d.Manifold.extrude(cs, y1 - y0).rotate([90.0, 0.0, 0.0]).translate([cx, y1, 0.0])
            else:
                continue
            lower_m = lower_m - cut
        elif face in ("-x", "+x"):
            x0, x1 = (-span_x, -float(lower["width_mm"]) * 0.2) if face == "-x" else (float(lower["width_mm"]) * 0.2, span_x)
            cy = float(c.get("y_mm", 0.0))
            if ctype == "u_slot":
                z0 = float(c["z_min_mm"])
                z1 = float(c.get("z_max_mm", lz1 + 1.0))
                cut = m3d.Manifold.cube([x1 - x0, float(c["width_mm"]), z1 - z0], center=True).translate(
                    [0.5 * (x0 + x1), cy, 0.5 * (z0 + z1)]
                )
            elif ctype == "peaked_rect":
                cs = m3d.CrossSection([[list(pt) for pt in _peaked_poly_2d(float(c["width_mm"]), float(c["z_min_mm"]), float(c["side_height_mm"]))]])
                cut = m3d.Manifold.extrude(cs, x1 - x0).rotate([90.0, 0.0, 90.0]).translate([x0, cy, 0.0])
            elif ctype == "teardrop":
                cs = m3d.CrossSection([[list(pt) for pt in _teardrop_poly_2d(float(c["radius_mm"]), float(c["z_center_mm"]))]])
                cut = m3d.Manifold.extrude(cs, x1 - x0).rotate([90.0, 0.0, 90.0]).translate([x0, cy, 0.0])
            else:
                continue
            lower_m = lower_m - cut

    top_ch = min(2.0, float(upper.get("top_fillet_mm", 2.0)))
    upper_m = _make_tier_solid(upper, uz0, uz1, inset=0.0, top_chamfer=top_ch) - _make_tier_solid(upper, uz0 - 2.0, uz1 - wall, inset=wall)
    for c in cutouts:
        if c.get("part") != "upper":
            continue
        if str(c["type"]).lower() == "top_bore":
            bt = m3d.Manifold.cylinder(wall + 4.0, float(c["radius_mm"]), float(c["radius_mm"]), 48).translate(
                [float(c.get("x_mm", 0.0)), float(c.get("y_mm", 0.0)), uz1 - wall - 2.0]
            )
            upper_m = upper_m - bt

    def _save(m: Any, path: Path, hdr: str) -> None:
        mesh = m.to_mesh()
        v = np.asarray(mesh.vert_properties[:, :3], dtype=np.float64)
        f = np.asarray(mesh.tri_verts, dtype=np.int32)
        write_binary_stl(path, v, f, hdr)

    out_dir.mkdir(parents=True, exist_ok=True)
    stl_l = out_dir / "shell-lower.stl"
    stl_u = out_dir / "shell-upper.stl"
    _save(lower_m, stl_l, "AI-Fab MassingShell [manifold3d lower]")
    _save(upper_m, stl_u, "AI-Fab MassingShell [manifold3d upper]")
    dt = time.perf_counter() - t0
    return {
        "engine": "manifold3d",
        "build_sec": round(dt, 3),
        "stl_paths": {"lower": str(stl_l), "upper": str(stl_u)},
        "step_paths": {},
        "notes": [],
    }


# ---------------------------------------------------------------------------
# Tier 3: Zero-Dependency Pure Python + NumPy Closed-Shell SDF Fallback
# ---------------------------------------------------------------------------

def _build_with_sdf(spec: dict[str, Any], out_dir: Path, *, voxel_mm: float = 1.1, max_grid_dim: int = 104) -> dict[str, Any]:
    t0 = time.perf_counter()
    wall = float(spec.get("wall_mm", 3.0))
    lower = spec["lower"]
    upper = spec["upper"]
    posts = spec.get("posts") or []
    cutouts = spec.get("cutouts") or []

    def _tier_sdf(X, Y, Z, tier: dict[str, Any], z0: float, z1: float, inset: float = 0.0, bevel: float = 0.0):
        shape = str(tier.get("shape", "elliptical_cylinder")).lower()
        w = max(2.0, float(tier["width_mm"]) - 2.0 * inset)
        d = max(2.0, float(tier["depth_mm"]) - 2.0 * inset)
        if shape in ("elliptical_cylinder", "cylinder"):
            rx = (min(w, d) * 0.5) if shape == "cylinder" else (w * 0.5)
            ry = (min(w, d) * 0.5) if shape == "cylinder" else (d * 0.5)
            return sd_elliptical_cylinder(X, Y, Z, rx, ry, z0, z1, bevel=bevel)
        if shape == "chamfered_box":
            hw, hd = w * 0.5, d * 0.5
            ch = max(0.2, min(float(tier.get("chamfer_mm", 8.0)) - inset * 0.4142, 0.45 * min(w, d)))
            d_box = np.maximum(np.abs(X) - hw, np.abs(Y) - hd)
            d_diag = (np.abs(X) + np.abs(Y) - (hw + hd - ch)) / math.sqrt(2.0)
            d_2d = np.maximum(d_box, d_diag)
            d_z = np.maximum(z0 - Z, Z - z1)
            return np.maximum(d_2d, d_z)
        if shape == "tapered_cylinder":
            tz0, tz1 = float(tier["z_min_mm"]), float(tier["z_max_mm"])
            th = max(tz1 - tz0, 1e-6)
            tw, td = _taper_top_dims(tier, inset=inset)
            t = np.clip((Z - tz0) / th, 0.0, 1.0)
            rx = np.maximum(1.0, (w + (tw - w) * t) * 0.5)
            ry = np.maximum(1.0, (d + (td - d) * t) * 0.5)
            k = np.hypot(X / rx, Y / ry)
            r_eff = np.sqrt(rx * ry)
            d_rad = (k - 1.0) * r_eff
            d_z = np.maximum(z0 - Z, Z - z1)
            return np.maximum(d_rad, d_z)
        cr = max(0.5, float(tier.get("corner_radius_mm", 6.0)) - inset)
        return sd_rounded_box(X, Y, Z, 0.0, 0.0, 0.5 * (z0 + z1), w, d, z1 - z0, r=max(cr, bevel))

    lz0, lz1 = float(lower["z_min_mm"]), float(lower["z_max_mm"])
    uz0, uz1 = float(upper["z_min_mm"]), float(upper["z_max_mm"])
    span_x = float(lower["width_mm"]) * 0.65
    span_y = float(lower["depth_mm"]) * 0.65

    def lower_sdf(X, Y, Z):
        d = np.maximum(
            _tier_sdf(X, Y, Z, lower, lz0, lz1, inset=0.0),
            -_tier_sdf(X, Y, Z, lower, lz0 + wall, lz1 + 4.0, inset=wall),
        )
        for p in posts:
            px, py = float(p["x_mm"]), float(p["y_mm"])
            pr = float(p.get("outer_radius_mm", 3.2))
            pz1 = float(p.get("z_top_mm", lz0 + wall + 8.0))
            br = float(p.get("bore_radius_mm", 1.6))
            bd = float(p.get("bore_depth_mm", 3.4))
            d_post = np.maximum(np.hypot(X - px, Y - py) - pr, np.maximum(lz0 - Z, Z - pz1))
            d = np.minimum(d, d_post)
            if br > 0.0 and bd > 0.0:
                d_bore = np.maximum(np.hypot(X - px, Y - py) - br, np.maximum((pz1 - bd) - Z, Z - (pz1 + 1.0)))
                d = np.maximum(d, -d_bore)
        for c in cutouts:
            if c.get("part", "lower") != "lower":
                continue
            ctype = str(c["type"]).lower()
            face = str(c.get("face", "-y")).lower()
            if face in ("-y", "+y"):
                y0, y1 = (-span_y, -float(lower["depth_mm"]) * 0.2) if face == "-y" else (float(lower["depth_mm"]) * 0.2, span_y)
                cx = float(c.get("x_mm", 0.0))
                if ctype == "u_slot":
                    z0 = float(c["z_min_mm"])
                    z1 = float(c.get("z_max_mm", lz1 + 2.0))
                    dc = np.maximum(np.maximum(np.abs(X - cx) - float(c["width_mm"]) * 0.5, np.maximum(y0 - Y, Y - y1)), np.maximum(z0 - Z, Z - z1))
                elif ctype == "peaked_rect":
                    dc = sd_peaked_cutout_y(X, Y, Z, cx, y0, y1, float(c["width_mm"]), float(c["z_min_mm"]), float(c["side_height_mm"]))
                elif ctype == "teardrop":
                    dc = sd_teardrop_cutout_y(X, Y, Z, cx, y0, y1, float(c["radius_mm"]), float(c["z_center_mm"]))
                else:
                    continue
                d = np.maximum(d, -dc)
            elif face in ("-x", "+x"):
                x0, x1 = (-span_x, -float(lower["width_mm"]) * 0.2) if face == "-x" else (float(lower["width_mm"]) * 0.2, span_x)
                cy = float(c.get("y_mm", 0.0))
                if ctype == "u_slot":
                    z0 = float(c["z_min_mm"])
                    z1 = float(c.get("z_max_mm", lz1 + 2.0))
                    dc = np.maximum(np.maximum(np.abs(Y - cy) - float(c["width_mm"]) * 0.5, np.maximum(x0 - X, X - x1)), np.maximum(z0 - Z, Z - z1))
                elif ctype == "peaked_rect":
                    dc = sd_peaked_cutout_x(X, Y, Z, x0, x1, cy, float(c["width_mm"]), float(c["z_min_mm"]), float(c["side_height_mm"]))
                else:
                    continue
                d = np.maximum(d, -dc)
        return d

    def upper_sdf(X, Y, Z):
        bev = min(2.0, float(upper.get("top_fillet_mm", 2.0)))
        outer = np.maximum(_tier_sdf(X, Y, Z, upper, uz0 - 4.0, uz1, inset=0.0, bevel=bev), uz0 - Z)
        cav = _tier_sdf(X, Y, Z, upper, uz0 - 5.0, uz1 - wall, inset=wall, bevel=max(0.0, bev - 1.0))
        d = np.maximum(outer, -cav)
        for c in cutouts:
            if c.get("part") != "upper":
                continue
            if str(c["type"]).lower() == "top_bore":
                cx, cy, r = float(c.get("x_mm", 0.0)), float(c.get("y_mm", 0.0)), float(c["radius_mm"])
                db = np.maximum(np.hypot(X - cx, Y - cy) - r, np.maximum((uz1 - wall - 2.0) - Z, Z - (uz1 + 2.0)))
                d = np.maximum(d, -db)
        return d

    def _grid_shape(bmin, bmax):
        return tuple(max(24, min(max_grid_dim, int(round((hi - lo) / voxel_mm)) + 1)) for lo, hi in zip(bmin, bmax))

    pad = 3.0
    lw, ld = float(lower["width_mm"]) * 0.5 + pad, float(lower["depth_mm"]) * 0.5 + pad
    uw, ud = float(upper["width_mm"]) * 0.5 + pad, float(upper["depth_mm"]) * 0.5 + pad
    bmin_l, bmax_l = (-lw, -ld, lz0 - 2.0), (lw, ld, lz1 + 2.0)
    bmin_u, bmax_u = (-uw, -ud, uz0 - 2.0), (uw, ud, uz1 + 2.0)

    vl, fl = marching_tetrahedra(lower_sdf, bmin_l, bmax_l, _grid_shape(bmin_l, bmax_l))
    vu, fu = marching_tetrahedra(upper_sdf, bmin_u, bmax_u, _grid_shape(bmin_u, bmax_u))

    out_dir.mkdir(parents=True, exist_ok=True)
    stl_l = out_dir / "shell-lower.stl"
    stl_u = out_dir / "shell-upper.stl"
    write_binary_stl(stl_l, vl, fl, "AI-Fab MassingShell [sdf lower]")
    write_binary_stl(stl_u, vu, fu, "AI-Fab MassingShell [sdf upper]")
    dt = time.perf_counter() - t0
    return {
        "engine": "sdf",
        "build_sec": round(dt, 3),
        "stl_paths": {"lower": str(stl_l), "upper": str(stl_u)},
        "step_paths": {},
        "notes": [],
    }


def compile_massing_shell(
    spec: dict[str, Any],
    out_dir: Path,
    *,
    backend: str = "auto",
    voxel_mm: float = 1.1,
) -> dict[str, Any]:
    """Compile a Stage 1 `massing-spec` into printable Stage 3 clamshell STLs (and STEP when OCCT is present)."""
    errs = validate_massing_spec(spec)
    if errs:
        raise ValueError(f"Invalid massing-spec: {'; '.join(errs)}")

    chosen, fallback_chain = resolve_backend(backend)
    if chosen == "build123d":
        res = _build_with_build123d(spec, out_dir)
    elif chosen == "manifold3d":
        res = _build_with_manifold3d(spec, out_dir)
    else:
        res = _build_with_sdf(spec, out_dir, voxel_mm=voxel_mm)

    res["requested_backend"] = backend
    res["fallback_chain"] = fallback_chain
    res["massing_spec_hash"] = _spec_hash(spec)
    res["step_exported"] = bool(res.get("step_paths"))
    return res


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile Stage 1 massing-spec.json into Stage 3 clamshell STLs/STEPs.")
    parser.add_argument("spec_json", help="Path to design/massing-spec.json")
    parser.add_argument("--out-dir", required=True, help="Output directory for shell-lower/shell-upper STL/STEP")
    parser.add_argument("--backend", choices=ALLOWED_BACKENDS, default="auto", help="Geometry backend (default: auto)")
    parser.add_argument("--voxel-mm", type=float, default=1.1, help="Voxel pitch when using pure-Python SDF fallback")
    args = parser.parse_args(argv)

    spec = json.loads(Path(args.spec_json).read_text(encoding="utf-8"))
    report = compile_massing_shell(spec, Path(args.out_dir), backend=args.backend, voxel_mm=args.voxel_mm)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
