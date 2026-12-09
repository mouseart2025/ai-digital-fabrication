#!/usr/bin/env python3
"""Dual-Track CAD Export Helper: Mesh (.stl) + Industrial B-Rep (.step) (ARCH v0.6).

Supports exporting editable ISO 10303-21 AP214 `.step` files alongside `.stl`
whenever an OpenCASCADE Python binding (`build123d` or `cadquery`) is installed,
and audits any project's `design/exports/` directory for STEP deliverables.

Usage:
    python3 tools/fab_cad/step_export.py audit <exports_dir>
    python3 tools/fab_cad/step_export.py check-env
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any


def detect_brep_engine() -> dict[str, Any]:
    """Detect whether build123d / cadquery (OpenCASCADE B-Rep) is installed."""
    has_b123d = importlib.util.find_spec("build123d") is not None
    has_cq = importlib.util.find_spec("cadquery") is not None
    engine = "build123d" if has_b123d else ("cadquery" if has_cq else None)
    return {
        "step_export_available": engine is not None,
        "engine": engine,
        "install_hint": "pip install build123d  # enables single-source STL + ISO 10303 STEP export",
    }


def export_dual_track(solid: Any, out_stem: Path, stl_tolerance: float = 0.05) -> dict[str, str]:
    """Export a build123d or CadQuery B-Rep solid to both `.stl` and `.step`."""
    out_stem = out_stem.resolve()
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    stl_path = out_stem.with_suffix(".stl")
    step_path = out_stem.with_suffix(".step")

    mod = type(solid).__module__
    if mod.startswith("build123d"):
        from build123d import export_step, export_stl  # type: ignore

        export_stl(solid, str(stl_path), tolerance=stl_tolerance)
        export_step(solid, str(step_path))
    elif mod.startswith("cadquery"):
        import cadquery as cq  # type: ignore

        cq.exporters.export(solid, str(stl_path), tolerance=stl_tolerance)
        cq.exporters.export(solid, str(step_path))
    else:
        raise TypeError(f"Unsupported solid type for STEP export: {type(solid)} (expected build123d or cadquery)")

    return {"stl": str(stl_path), "step": str(step_path)}


def audit_step_exports(exports_dir: Path) -> dict[str, Any]:
    """Audit an exports directory for STL + STEP dual-track coverage."""
    d = exports_dir.resolve()
    stls = sorted(p.stem for p in d.glob("*.stl")) if d.exists() else []
    steps = sorted(p.stem for p in list(d.glob("*.step")) + list(d.glob("*.stp"))) if d.exists() else []
    missing_step = [s for s in stls if s not in set(steps)]
    valid_headers = []
    for p in list(d.glob("*.step")) + list(d.glob("*.stp")):
        head = p.read_text(encoding="utf-8", errors="ignore")[:120]
        if "ISO-10303-21" in head:
            valid_headers.append(p.name)
    status = "STEP_READY" if (stls and not missing_step and len(valid_headers) == len(steps)) else ("PARTIAL_STEP" if steps else "STL_ONLY")
    return {
        "status": status,
        "stl_count": len(stls),
        "step_count": len(steps),
        "valid_iso_step_files": valid_headers,
        "missing_step_for_stls": missing_step,
        "env": detect_brep_engine(),
    }


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python3 tools/fab_cad/step_export.py [check-env | audit <exports_dir>]", file=sys.stderr)
        return 2
    cmd = sys.argv[1]
    if cmd == "check-env":
        print(json.dumps(detect_brep_engine(), ensure_ascii=False, indent=2))
        return 0
    if cmd == "audit" and len(sys.argv) >= 3:
        print(json.dumps(audit_step_exports(Path(sys.argv[2])), ensure_ascii=False, indent=2))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
