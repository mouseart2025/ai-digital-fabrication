---
id: LSN-0028
type: lesson
title: "Declarative 2-Layer KiCad 9 PCB Compiler Eliminates Raw pcbnew Routing Deadlocks"
category: electronics
severity: critical
lifecycle: draft
evidence: E2
created: 2026-12-10
updated: 2026-12-10
source_projects: ["pilot-10", "03-desk-pomodoro", "tools/fab_pcb"]
tags: [kicad, pcb, auto-router, drc, declarative-compiler, 2-layer, fabrication]
---

# LSN-0028: Declarative 2-Layer KiCad 9 PCB Compiler Eliminates Raw `pcbnew` Routing Deadlocks

## Symptom & Root Cause

In shadow-test runs (`pilot-10` and `03-desk-pomodoro`), asking AI agents to hand-author 400+ lines of raw KiCad `pcbnew` / S-expression coordinates produced two systemic failure modes:

1. **70-minute DRC / Routing Deadlocks (`pilot-10`)**: After context compaction, agents re-wrote manual track coordinates blindly, triggering cascading clearance and drill collisions and stalling indefinitely.
2. **Broken Board Geometry & Single-Layer Fallback (`03-desk-pomodoro`)**: Generated circular Ø66 mm PCB had **54 DRC errors**, **13 unconnected pads**, **31 non-45° traces**, **`B.Cu = 0` segments**, overlapping footprints (`U1` colliding with `LED5`), and copper traces literally exiting the circular `Edge.Cuts` outline.

**Root Cause**: Expecting an LLM to solve 2D computational geometry (courtyard OBB intersection, circular outline containment, 2-layer obstacle avoidance, and exact 0°/45°/90° off-grid pad escapes) via raw floating-point coordinate text generation is structurally fragile.

## Architectural Fix (`tools/fab_pcb/`)

Implemented a zero-dependency Python 3.9+ declarative 2-layer KiCad 9 PCB compiler ([build_pcb.py](../../tools/fab_pcb/build_pcb.py), [footprints.py](../../tools/fab_pcb/footprints.py), [router.py](../../tools/fab_pcb/router.py), verified against [kicad_gate.py](../../tools/fab_gates/kicad_gate.py)):

- **Declarative Input (`pcb-manifest.json`)**: The agent only specifies board outline (`circle`, `rect`, `rounded_rect`, `polygon`), design rules, component placement (`ref`, `type`, `x`, `y`, `rot`), and logical `pins` net mapping (~60 lines of JSON instead of ~450 lines of `pcbnew` code).
- **Pre-Route Placement Audit**: Runs OBB Separating Axis Theorem (SAT) courtyard overlap checks, board-outline pad containment checks, and inter-footprint hole-to-hole wall checks (`>= 0.50 mm`) *before* routing starts.
- **2-Layer A* Auto-Router (`F.Cu` + `B.Cu`)**:
  - Strict board-outline containment mask (`edge_clearance >= 0.75 mm`).
  - Manhattan layer preference + high turn penalty + greedy 45° polyline smoothing (collapses staircases into clean long runs).
  - Exact 0°/45°/90° off-grid pad escape doglegs (`non_45_count == 0`).
  - Automatic SMD `GND` via-stitching into the `B.Cu` ground plane when `gnd_pour: true`.
- **Automated KiCad 9 Post-Processing**: Executes C++ `ZONE_FILLER`, exports 7-layer Gerbers + Excellon drill zip (`*-gerbers.zip`) and board-cropped `blueprint-top.svg` / `blueprint-bottom.svg`, and runs `tools/fab_gates/kicad_gate.py`.

## Verification Evidence

Stress-tested on two boards with real KiCad 9 `kicad-cli` and `tools/fab_gates/kicad_gate.py`:

| Benchmark Board | Outline | Components / Nets | Segments (`F.Cu` / `B.Cu` / Vias) | DRC Errors | Unconnected | `non_45_count` | `staircase_zigzags` | Gate Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Circular Pomodoro Dial | Ø66 mm `circle` | 12 / 12 | 65 (`56` / `9` / `16`) | **0** | **0** | **0** | **1** (≤ 8) | **PASS** |
| Rounded Sensor Carrier | 56×42 mm `rounded_rect` | 12 / 11 | 36 (`25` / `11` / `6`) | **0** | **0** | **0** | **0** (≤ 8) | **PASS** |

## Rule for Future Projects

- **Default to `tools/fab_pcb/build_pcb.py`** for all 2-layer KiCad 9 PCB generation instead of writing raw `pcbnew` / manual segment-coordinate scripts.
- Only use `manual_routes` inside `pcb-manifest.json` when a specific high-current or differential trace requires custom geometry; let the compiler handle placement auditing, A* routing, GND via-stitching, copper pour filling, Gerber/SVG export, and `kicad_gate.py` verification.
