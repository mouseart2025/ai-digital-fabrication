#!/usr/bin/env python3
"""Stage 1 vs Stage 3 3-View Silhouette IoU Hard Gate (Zero External Dependencies).

Prevents Stage 3 enclosure CAD from silently drifting away from the Stage 1
user-approved concept massing (`design/massing-spec.json`). Rasterizes the
exported shell STLs onto 3 orthographic planes (`Front_XZ`, `Side_YZ`, `Top_XY`)
using exact 2D triangle rasterization in pure NumPy and compares against the
analytical Stage 1 massing silhouette.

Thresholds:
  - `min_mean_iou = 0.85`
  - `min_view_iou = 0.80` (catches topology swaps such as turning an elliptical
    cylinder into a truncated ellipsoid where Front/Side collapse to ~0.68)

Usage:
    python3 tools/fab_gates/silhouette_gate.py <project_dir>
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

from tools.fab_cad.organic_shell import read_binary_stl_triangles


def _rasterize_tris_2d(
    tris: np.ndarray,
    ax0: int,
    ax1: int,
    b0: tuple[float, float],
    b1: tuple[float, float],
    res: int = 192,
) -> np.ndarray:
    """Exact 2D triangle rasterization via per-triangle bounding-box barycentric test."""
    g0 = np.linspace(b0[0], b0[1], res)
    g1 = np.linspace(b1[0], b1[1], res)
    du = (b0[1] - b0[0]) / max(1, res - 1)
    dv = (b1[1] - b1[0]) / max(1, res - 1)
    mask = np.zeros((res, res), dtype=bool)
    p0 = tris[:, 0, [ax0, ax1]]
    p1 = tris[:, 1, [ax0, ax1]]
    p2 = tris[:, 2, [ax0, ax1]]
    for i in range(len(tris)):
        x0, y0 = float(p0[i, 0]), float(p0[i, 1])
        x1, y1 = float(p1[i, 0]), float(p1[i, 1])
        x2, y2 = float(p2[i, 0]), float(p2[i, 1])
        mnx = max(0, int(math.floor((min(x0, x1, x2) - b0[0]) / du)))
        mxx = min(res - 1, int(math.ceil((max(x0, x1, x2) - b0[0]) / du)))
        mny = max(0, int(math.floor((min(y0, y1, y2) - b1[0]) / dv)))
        mxy = min(res - 1, int(math.ceil((max(y0, y1, y2) - b1[0]) / dv)))
        if mnx > mxx or mny > mxy:
            continue
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-12:
            continue
        uu, vv = np.meshgrid(g0[mnx : mxx + 1], g1[mny : mxy + 1])
        a = ((y1 - y2) * (uu - x2) + (x2 - x1) * (vv - y2)) / den
        b = ((y2 - y0) * (uu - x2) + (x0 - x2) * (vv - y2)) / den
        c = 1.0 - a - b
        mask[mny : mxy + 1, mnx : mxx + 1] |= (a >= -1e-4) & (b >= -1e-4) & (c >= -1e-4)
    return mask


def _reference_mask_from_spec(
    spec: dict[str, Any],
    view: str,
    U: np.ndarray,
    V: np.ndarray,
) -> np.ndarray:
    """Compute exact 2D orthographic silhouette mask from `massing-spec.json`."""
    mask = np.zeros(U.shape, dtype=bool)
    for key in ("lower", "upper"):
        tier = spec.get(key)
        if not isinstance(tier, dict):
            continue
        shape = str(tier.get("shape", "elliptical_cylinder")).lower()
        rx = float(tier["width_mm"]) * 0.5
        ry = float(tier["depth_mm"]) * 0.5
        z0 = float(tier["z_min_mm"])
        z1 = float(tier["z_max_mm"])
        if shape == "cylinder":
            r = min(rx, ry)
            rx = ry = r
        if shape == "tapered_cylinder":
            scale = float(tier.get("top_scale", 0.78))
            trx = float(tier.get("top_width_mm", rx * 2.0 * scale)) * 0.5
            try_ = float(tier.get("top_depth_mm", ry * 2.0 * scale)) * 0.5
            h = max(z1 - z0, 1e-6)
            t = np.clip((V - z0) / h, 0.0, 1.0)
            if view == "Front_XZ":
                rx_z = rx + (trx - rx) * t
                mask |= (np.abs(U) <= rx_z) & (V >= z0) & (V <= z1)
            elif view == "Side_YZ":
                ry_z = ry + (try_ - ry) * t
                mask |= (np.abs(U) <= ry_z) & (V >= z0) & (V <= z1)
            elif view == "Top_XY":
                rmx = max(rx, trx, 1e-6)
                rmy = max(ry, try_, 1e-6)
                mask |= ((U / rmx) ** 2 + (V / rmy) ** 2) <= 1.0
            continue
        if view == "Front_XZ":
            mask |= (np.abs(U) <= rx) & (V >= z0) & (V <= z1)
        elif view == "Side_YZ":
            mask |= (np.abs(U) <= ry) & (V >= z0) & (V <= z1)
        elif view == "Top_XY":
            if shape in ("elliptical_cylinder", "cylinder"):
                mask |= ((U / max(rx, 1e-6)) ** 2 + (V / max(ry, 1e-6)) ** 2) <= 1.0
            elif shape == "chamfered_box":
                c = max(0.0, min(float(tier.get("chamfer_mm", 8.0)), 0.45 * min(rx * 2, ry * 2)))
                mask |= (np.abs(U) <= rx + 1e-6) & (np.abs(V) <= ry + 1e-6) & ((np.abs(U) + np.abs(V)) <= (rx + ry - c) + 1e-6)
            else:
                cr = max(0.0, min(float(tier.get("corner_radius_mm", 6.0)), 0.45 * min(rx * 2, ry * 2)))
                qx = np.maximum(np.abs(U) - (rx - cr), 0.0)
                qy = np.maximum(np.abs(V) - (ry - cr), 0.0)
                mask |= np.hypot(qx, qy) <= cr + 1e-6
    return mask


def run_silhouette_gate(
    massing_spec: dict[str, Any],
    shell_stls: list[Path],
    *,
    min_mean_iou: float = 0.85,
    min_view_iou: float = 0.80,
    res: int = 192,
) -> dict[str, Any]:
    """Compare exported Stage 3 shell STLs against Stage 1 `massing-spec.json`."""
    if not shell_stls:
        return {
            "status": "FAIL",
            "errors": ["No shell STL files provided for silhouette verification."],
            "warnings": [],
            "ious": {},
        }

    tris_list = [read_binary_stl_triangles(p) for p in shell_stls if p.is_file()]
    if not tris_list:
        return {
            "status": "FAIL",
            "errors": ["None of the specified shell STL files exist."],
            "warnings": [],
            "ious": {},
        }
    all_tris = np.concatenate(tris_list, axis=0)

    # Determine unified orthographic bounding box covering both Stage 1 spec and Stage 3 mesh
    lower = massing_spec.get("lower") or {}
    upper = massing_spec.get("upper") or {}
    max_rx = max(float(lower.get("width_mm", 100.0)), float(upper.get("width_mm", 100.0))) * 0.5
    max_ry = max(float(lower.get("depth_mm", 80.0)), float(upper.get("depth_mm", 80.0))) * 0.5
    min_z = min(float(lower.get("z_min_mm", 0.0)), float(all_tris[:, :, 2].min()))
    max_z = max(float(upper.get("z_max_mm", 50.0)), float(all_tris[:, :, 2].max()))
    pad = 4.0
    bx = (-max(max_rx, float(np.abs(all_tris[:, :, 0]).max())) - pad, max(max_rx, float(np.abs(all_tris[:, :, 0]).max())) + pad)
    by = (-max(max_ry, float(np.abs(all_tris[:, :, 1]).max())) - pad, max(max_ry, float(np.abs(all_tris[:, :, 1]).max())) + pad)
    bz = (min_z - pad, max_z + pad)

    ious: dict[str, float] = {}
    for view, (a0, a1, b0, b1) in (
        ("Front_XZ", (0, 2, bx, bz)),
        ("Side_YZ", (1, 2, by, bz)),
        ("Top_XY", (0, 1, bx, by)),
    ):
        g0 = np.linspace(b0[0], b0[1], res)
        g1 = np.linspace(b1[0], b1[1], res)
        U, V = np.meshgrid(g0, g1)
        m_ref = _reference_mask_from_spec(massing_spec, view, U, V)
        m_cur = _rasterize_tris_2d(all_tris, a0, a1, b0, b1, res=res)
        inter = int(np.logical_and(m_ref, m_cur).sum())
        union = int(np.logical_or(m_ref, m_cur).sum())
        ious[view] = round(inter / max(union, 1), 4)

    mean_iou = round(sum(ious.values()) / 3.0, 4)
    ious["Mean"] = mean_iou

    errors: list[str] = []
    warnings: list[str] = []
    for vname in ("Front_XZ", "Side_YZ", "Top_XY"):
        if ious[vname] < min_view_iou:
            errors.append(
                f"[SILHOUETTE-DRIFT] {vname} IoU={ious[vname]:.3f} < {min_view_iou:.2f}; "
                f"Stage 3 shell topology drifted from Stage 1 massing-spec."
            )
    if mean_iou < min_mean_iou:
        errors.append(
            f"[SILHOUETTE-MEAN] Mean 3-view IoU={mean_iou:.3f} < {min_mean_iou:.2f} "
            f"(Front={ious['Front_XZ']:.3f}, Side={ious['Side_YZ']:.3f}, Top={ious['Top_XY']:.3f})."
        )
    elif mean_iou < min_mean_iou + 0.05:
        warnings.append(f"Mean 3-view Silhouette IoU={mean_iou:.3f} is close to floor {min_mean_iou:.2f}.")

    return {
        "status": "FAIL" if errors else ("WARN" if warnings else "PASS"),
        "ious": ious,
        "thresholds": {"min_mean_iou": min_mean_iou, "min_view_iou": min_view_iou},
        "stl_files": [p.name for p in shell_stls],
        "errors": errors,
        "warnings": warnings,
    }


def _select_shell_stls(project_dir: Path) -> list[Path]:
    for cand in (project_dir / "design" / "exports", project_dir / "exports", project_dir / "stl"):
        if cand.is_dir():
            stls = sorted(cand.glob("*.stl"))
            shells = [p for p in stls if "shell" in p.stem.lower() or "body" in p.stem.lower()]
            return shells if shells else stls
    return []


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python3 tools/fab_gates/silhouette_gate.py <project_dir>", file=sys.stderr)
        return 2
    proj = Path(sys.argv[1]).resolve()
    spec_path = proj / "design" / "massing-spec.json"
    if not spec_path.is_file():
        print(json.dumps({"status": "SKIPPED_NO_MASSING_SPEC", "path": str(spec_path)}, indent=2))
        return 0
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    stls = _select_shell_stls(proj)
    rep = run_silhouette_gate(spec, stls)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["status"] in ("PASS", "WARN") else 1


if __name__ == "__main__":
    raise SystemExit(main())
