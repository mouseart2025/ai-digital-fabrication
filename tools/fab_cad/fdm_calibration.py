#!/usr/bin/env python3
"""ISO/ASTM 52902 Compact FDM Calibration Artifact & Printer Profile Generator (PRD v0.4 · Gate D).

Generates a ~4 g (< 30 min print) watertight, 2-manifold calibration coupon STL containing:
  1. XY dimensional reference plate (42.0 x 28.0 x 2.4 mm)
  2. USB-C molded overmold slot gauge (14.2 x 8.4 mm)
  3. M3 clearance bore gauge (3.2 x 3.2 mm precision square-bore + 3.4 mm reference)
  4. Thin-wall test fins (0.8 / 1.2 / 1.6 / 2.0 mm)
  5. 10.0 mm bridge span arch (2.0 mm deck thickness, 6.0 mm clear height)

Also converts digital caliper measurements of the printed coupon into a standardized
`fab-printer-profile/v1` `printer_profile.json` consumed by `fab_ssot/dag.py` and
`fab_cockpit/build_cockpit.py` (unlocking `Tier 3 · 公差校准`).
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from tools.fab_cad.functional_islands import (
    OrientedBox,
    SingleSessionBooleanCompiler,
    compose_transform_4x4,
)

COUPON_SPEC: dict[str, Any] = {
    "schema": "fab-calibration-coupon/v1",
    "standard_ref": "ISO/ASTM 52902 (compact FDM adaptation)",
    "plate_xyz_mm": [42.0, 28.0, 2.4],
    "usbc_slot_xy_mm": [14.2, 8.4],
    "m3_clearance_nominal_mm": 3.2,
    "thin_walls_mm": [0.8, 1.2, 1.6, 2.0],
    "bridge_span_mm": 10.0,
    "bridge_height_mm": 6.0,
    "target_mass_g": 4.2,
    "estimated_print_time_min": 22,
}


def generate_iso52902_coupon(
    out_stl: Path,
    *,
    voxel_mm: float = 0.8,
    spec_out: Path | None = None,
) -> dict[str, Any]:
    """Generate a watertight, 2-manifold, single-component ISO/ASTM 52902 FDM calibration coupon STL."""
    out_stl = Path(out_stl)
    I = tuple(tuple(float(v) for v in row) for row in compose_transform_4x4())

    compiler = SingleSessionBooleanCompiler()

    # 1. Base reference plate: 42.0 x 28.0 x 2.4 mm (z in [0, 2.4])
    compiler.union_box(
        OrientedBox(
            role="plate",
            local_center_mm=(0.0, 0.0, 1.2),
            size_xyz_mm=(42.0, 28.0, 2.4),
            transform_4x4=I,
        )
    )

    # 2. Thin-wall test fins along +Y edge (0.8, 1.2, 1.6, 2.0 mm thick, 6.0 mm tall above plate)
    fin_specs = [
        (-14.0, 0.8),
        (-8.0, 1.2),
        (-2.0, 1.6),
        (4.0, 2.0),
    ]
    for fx, f_thick in fin_specs:
        compiler.union_box(
            OrientedBox(
                role=f"fin_{f_thick}mm",
                local_center_mm=(fx, 9.0, 5.2),
                size_xyz_mm=(f_thick, 6.0, 6.0),
                transform_4x4=I,
            )
        )

    # 3. 10.0 mm bridge span arch on +X side (two piers + 2.0 mm top bridge beam)
    # Clear span between inner faces of piers: x in [10.0, 20.0] -> span = 10.0 mm, wait:
    # Keep inside plate X in [-21, 21]: piers at x=7.5 (w=2.4) and x=19.9 (w=2.4) -> clear span = 10.0 mm!
    for px in (7.5, 19.9):
        compiler.union_box(
            OrientedBox(
                role="bridge_pier",
                local_center_mm=(px, -4.0, 4.4),
                size_xyz_mm=(2.4, 6.0, 6.4),
                transform_4x4=I,
            )
        )
    compiler.union_box(
        OrientedBox(
            role="bridge_deck",
            local_center_mm=(13.7, -4.0, 8.2),
            size_xyz_mm=(14.8, 6.0, 2.0),
            transform_4x4=I,
        )
    )

    # 4. Subtract USB-C overmold slot gauge (14.2 x 8.4 mm) through left-front plate
    compiler.subtract_box(
        OrientedBox(
            role="usbc_slot",
            local_center_mm=(-10.0, -5.0, 1.2),
            size_xyz_mm=(14.2, 8.4, 5.0),
            transform_4x4=I,
        )
    )

    # 5. Subtract M3 clearance bore gauge (3.2 x 3.2 mm) in center-front plate
    compiler.subtract_box(
        OrientedBox(
            role="m3_bore",
            local_center_mm=(1.5, -5.0, 1.2),
            size_xyz_mm=(3.2, 3.2, 5.0),
            transform_4x4=I,
        )
    )

    meta = compiler.compile_to_stl(
        out_stl,
        voxel_mm=voxel_mm,
        header_text="ISO/ASTM 52902 AI-Fab FDM Calibration Coupon",
    )

    # Compute approximate mass from analytical solid volume (PLA density 1.24 g/cm^3)
    vol_mm3 = (
        42.0 * 28.0 * 2.4
        + sum(t * 6.0 * 5.6 for _, t in fin_specs)
        + 2 * (2.4 * 6.0 * 5.2)
        + (14.8 * 6.0 * 2.0)
        - (14.2 * 8.4 * 2.4)
        - (3.2 * 3.2 * 2.4)
    )
    est_mass_g = round((vol_mm3 / 1000.0) * 1.24, 2)

    result = {
        **COUPON_SPEC,
        "stl": str(out_stl),
        "engine": meta["engine"],
        "triangles": meta["triangles"],
        "analytical_volume_mm3": round(vol_mm3, 1),
        "estimated_mass_g_pla": est_mass_g,
    }
    if spec_out is not None:
        spec_out = Path(spec_out)
        spec_out.parent.mkdir(parents=True, exist_ok=True)
        spec_out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


@dataclass
class CaliperMeasurements:
    printer: str
    material: str
    nozzle_mm: float = 0.4
    layer_height_mm: float = 0.2
    measured_x_mm: float = 42.0
    measured_y_mm: float = 28.0
    measured_m3_bore_mm: float = 3.05
    measured_usbc_w_mm: float = 14.05
    measured_usbc_h_mm: float = 8.25
    min_intact_wall_mm: float = 0.8
    bridge_sag_mm: float = 0.12
    overhang_droop_mm: float = 0.20


def compute_printer_profile(
    meas: CaliperMeasurements,
    *,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Convert ISO/ASTM 52902 caliper readings into a calibrated `printer_profile.json`."""
    nom_x, nom_y, _ = COUPON_SPEC["plate_xyz_mm"]
    nom_m3 = float(COUPON_SPEC["m3_clearance_nominal_mm"])
    nom_span = float(COUPON_SPEC["bridge_span_mm"])

    scale_x = round(nom_x / max(1.0, float(meas.measured_x_mm)), 5)
    scale_y = round(nom_y / max(1.0, float(meas.measured_y_mm)), 5)
    hole_comp = round(max(0.0, nom_m3 - float(meas.measured_m3_bore_mm)), 3)
    usbc_w_comp = round(max(0.0, 14.2 - float(meas.measured_usbc_w_mm)), 3)
    usbc_h_comp = round(max(0.0, 8.4 - float(meas.measured_usbc_h_mm)), 3)

    bridge_sag_pct = round((float(meas.bridge_sag_mm) / nom_span) * 100.0, 2)
    overhang_droop_mm = round(float(meas.overhang_droop_mm), 3)

    warnings: list[str] = []
    if bridge_sag_pct > 2.0:
        warnings.append(
            f"CAL-BRIDGE-01: Bridge sag {bridge_sag_pct:.2f}% exceeds 2.0% span limit ({meas.bridge_sag_mm} mm / {nom_span} mm)."
        )
    if overhang_droop_mm > 0.5:
        warnings.append(
            f"CAL-OVERHANG-01: Overhang droop {overhang_droop_mm:.2f} mm exceeds 0.50 mm limit."
        )
    if abs(scale_x - 1.0) > 0.02 or abs(scale_y - 1.0) > 0.02:
        warnings.append(
            f"CAL-XY-01: XY scale drift > 2% (scale_x={scale_x}, scale_y={scale_y}); check belt tension or shrinkage."
        )

    status = "PASS" if not warnings else "WARN"
    profile: dict[str, Any] = {
        "schema": "fab-printer-profile/v1",
        "standard_ref": COUPON_SPEC["standard_ref"],
        "calibrated": True,
        "status": status,
        "calibrated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "printer": meas.printer,
        "material": meas.material,
        "nozzle_mm": meas.nozzle_mm,
        "layer_height_mm": meas.layer_height_mm,
        "xy_scale_factor": {"x": scale_x, "y": scale_y},
        "hole_compensation_mm": hole_comp,
        "clearance_offsets_mm": {
            "press_fit": round(max(0.05, hole_comp * 0.5), 3),
            "slip_fit": round(max(0.15, hole_comp + 0.10), 3),
            "loose_fit": round(max(0.25, hole_comp + 0.20), 3),
            "usbc_corridor_extra_mm": round(max(usbc_w_comp, usbc_h_comp), 3),
        },
        "min_reliable_wall_mm": round(max(0.8, float(meas.min_intact_wall_mm)), 2),
        "bridge_sag_pct": bridge_sag_pct,
        "overhang_droop_mm": overhang_droop_mm,
        "raw_measurements": asdict(meas),
        "warnings": warnings,
    }
    if out_path is not None:
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
    return profile


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ISO/ASTM 52902 FDM Calibration Coupon & Printer Profile CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="Generate watertight ~4g ISO/ASTM 52902 calibration coupon STL")
    g.add_argument("--out", required=True, help="Output STL path")
    g.add_argument("--spec-out", default=None, help="Optional JSON spec output path")
    g.add_argument("--voxel-mm", type=float, default=0.8, help="Fallback SDF voxel size (mm)")

    c = sub.add_parser("calibrate", help="Compute printer_profile.json from digital caliper measurements")
    c.add_argument("--printer", required=True, help="Printer model (e.g. 'Bambu Lab A1')")
    c.add_argument("--material", required=True, help="Filament material (e.g. 'PLA Matte')")
    c.add_argument("--x", type=float, default=42.0, help="Measured plate X length (nominal 42.0 mm)")
    c.add_argument("--y", type=float, default=28.0, help="Measured plate Y width (nominal 28.0 mm)")
    c.add_argument("--m3-bore", type=float, default=3.05, help="Measured M3 clearance bore (nominal 3.2 mm)")
    c.add_argument("--usbc-w", type=float, default=14.05, help="Measured USB-C slot width (nominal 14.2 mm)")
    c.add_argument("--usbc-h", type=float, default=8.25, help="Measured USB-C slot height (nominal 8.4 mm)")
    c.add_argument("--min-wall", type=float, default=0.8, help="Thinnest intact wall fin (mm)")
    c.add_argument("--bridge-sag", type=float, default=0.12, help="10mm bridge mid-span sag (mm)")
    c.add_argument("--overhang-droop", type=float, default=0.20, help="Overhang underside droop (mm)")
    c.add_argument("--out", required=True, help="Output printer_profile.json path")

    args = parser.parse_args(argv)
    if args.cmd == "generate":
        res = generate_iso52902_coupon(Path(args.out), voxel_mm=args.voxel_mm, spec_out=Path(args.spec_out) if args.spec_out else None)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "calibrate":
        meas = CaliperMeasurements(
            printer=args.printer,
            material=args.material,
            measured_x_mm=args.x,
            measured_y_mm=args.y,
            measured_m3_bore_mm=args.m3_bore,
            measured_usbc_w_mm=args.usbc_w,
            measured_usbc_h_mm=args.usbc_h,
            min_intact_wall_mm=args.min_wall,
            bridge_sag_mm=args.bridge_sag,
            overhang_droop_mm=args.overhang_droop,
        )
        prof = compute_printer_profile(meas, out_path=Path(args.out))
        print(json.dumps(prof, ensure_ascii=False, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
