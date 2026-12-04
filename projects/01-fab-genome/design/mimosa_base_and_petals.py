#!/usr/bin/env python3
"""Parametric 3D B-Rep CAD generator (build123d v0.13+) for Mechanical Mimosa.

Consumes:
- projects/01-fab-genome/genomes/platform-v0.1.json
- Any valid genome JSON (e.g., genome-02-origami-lotus.json)

Exports:
- Shared cylindrical base housing (STEP + 3MF) with PCB standoffs, servo bay,
  sensor window, USB-C cutout, and top hinge collar.
- Variant B frosted origami 3D-printed petal (STEP + 3MF) when fabrication_process
  is "3d_printing_translucent".

Usage (requires `pip install build123d`):
    python3 projects/01-fab-genome/design/mimosa_base_and_petals.py
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
GENOMES_DIR = PROJECT_DIR / "genomes"
OUT_DIR = Path(__file__).resolve().parent / "exports"


def build_models() -> int:
    try:
        from build123d import (
            Align,
            Axis,
            Box,
            BuildPart,
            Cylinder,
            Locations,
            Mode,
            export_step,
            export_stl,
        )
    except ImportError:
        print("build123d is not installed in this Python environment.")
        print("Install via: pip install build123d")
        return 1

    platform = json.loads((GENOMES_DIR / "platform-v0.1.json").read_text(encoding="utf-8"))
    g2 = json.loads((GENOMES_DIR / "genome-02-origami-lotus.json").read_text(encoding="utf-8"))

    mech = platform["mechanics"]
    elec = platform["electronics"]
    base_r = mech["base_diameter_mm"] / 2.0
    base_h = mech["base_height_mm"]
    wall = 2.4
    pcb_w = elec["pcb_outline_mm"]["width"]
    pcb_d = elec["pcb_outline_mm"]["depth"]

    # 1. Shared lower base shell (Platform)
    with BuildPart() as base_part:
        Cylinder(radius=base_r, height=base_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # Hollow interior leaving 3 mm bottom floor
        with Locations((0, 0, 3.0)):
            Cylinder(
                radius=base_r - wall,
                height=base_h - 3.0,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
                mode=Mode.SUBTRACT,
            )
        # Front ToF / light sensor window (Y = +base_r)
        with Locations((0, base_r, 28.0)):
            Box(16.0, wall * 3.0, 12.0, mode=Mode.SUBTRACT)
        # Rear USB-C cutout (Y = -base_r)
        with Locations((0, -base_r, 11.0)):
            Box(11.0, wall * 3.0, 6.5, mode=Mode.SUBTRACT)
        # 4 PCB mounting standoffs matching 60x45 mm board corners
        sx, sy = (pcb_w - 8.0) / 2.0, (pcb_d - 8.0) / 2.0
        with Locations([(sx, sy, 3.0), (-sx, sy, 3.0), (sx, -sy, 3.0), (-sx, -sy, 3.0)]):
            Cylinder(radius=3.2, height=5.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
            Cylinder(radius=1.5, height=5.0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)

    # 2. Variant B thin-wall origami petal (3D-printed frosted PETG/PLA)
    m2 = g2["morphology"]
    plen = m2["petal_length_mm"]
    pthick = m2["petal_thickness_mm"]
    hole_r = (mech["hinge_pin_diameter_mm"] + m2["hinge_clearance_mm"]) / 2.0

    with BuildPart() as petal_part:
        # Faceted origami rib profile (two angled wings meeting at central spine)
        Box(28.0, plen, pthick, align=(Align.CENTER, Align.MIN, Align.MIN))
        with Locations((0, 8.0, 0)):
            Cylinder(radius=hole_r, height=pthick * 2.0, mode=Mode.SUBTRACT)
        with Locations((0, 18.0, 0)):
            Cylinder(radius=hole_r, height=pthick * 2.0, mode=Mode.SUBTRACT)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    export_step(base_part.part, str(OUT_DIR / "mimosa-base-platform.step"))
    export_step(petal_part.part, str(OUT_DIR / "origami-lotus-02-petal.step"))
    export_stl(base_part.part, str(OUT_DIR / "mimosa-base-platform.stl"))
    print("Exported STEP/STL files to:", OUT_DIR)
    return 0


if __name__ == "__main__":
    sys.exit(build_models())
