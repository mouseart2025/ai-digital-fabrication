"""Reusable deterministic hardware verification gates for ai-digital-fabrication (ARCH v0.3).

Modules:
- stl_gate: Binary STL watertightness (open_boundary_edges == 0) & bounding-box/clearance checks.
- kicad_gate: KiCad 9 native ZONE_FILLER + DRC + Gerber export with graceful degradation when KiCad is absent.
- package_gate: Cockpit relative-link audit & standardized 6-folder delivery ZIP builder.
"""

from .stl_gate import parse_binary_stl, check_stl_watertight, check_bbox_overlap
from .kicad_gate import find_kicad_cli, find_kicad_python, run_kicad_gate
from .package_gate import check_html_links, build_6folder_zip

__all__ = [
    "parse_binary_stl",
    "check_stl_watertight",
    "check_bbox_overlap",
    "find_kicad_cli",
    "find_kicad_python",
    "run_kicad_gate",
    "check_html_links",
    "build_6folder_zip",
]
