"""Reusable deterministic hardware verification gates for ai-digital-fabrication (ARCH v0.4).

Modules:
- stl_gate: Binary STL watertightness (open_boundary_edges == 0) & bounding-box/clearance checks.
- kicad_gate: KiCad 9 native ZONE_FILLER + DRC + anti-staircase/drill-hazard/copper-pour/silkscreen checks.
- package_gate: Cockpit relative-link audit, interactivity tier & 6-folder delivery ZIP builder.
- visual_gate: Automatic 4-shot PNG rendering (PCB F.Cu/B.Cu, wiring, concept, WebGL cockpit) & non-blank pixel QA.
- firmware_gate: Firmware static sanity & real PlatformIO / arduino-cli compilation gate.
"""

from .stl_gate import parse_binary_stl, check_stl_watertight, check_bbox_overlap
from .kicad_gate import find_kicad_cli, find_kicad_python, run_kicad_gate
from .package_gate import check_html_links, build_6folder_zip
from .visual_gate import run_visual_gate
from .firmware_gate import run_firmware_gate

__all__ = [
    "parse_binary_stl",
    "check_stl_watertight",
    "check_bbox_overlap",
    "find_kicad_cli",
    "find_kicad_python",
    "run_kicad_gate",
    "check_html_links",
    "build_6folder_zip",
    "run_visual_gate",
    "run_firmware_gate",
]
