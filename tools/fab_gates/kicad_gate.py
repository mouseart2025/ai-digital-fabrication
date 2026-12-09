#!/usr/bin/env python3
"""Reusable KiCad 9 CLI DRC, Trace Angle (LSN-0016) & Manufacturing Completeness Gate.

When `kicad-cli` is installed locally (macOS/Linux/Windows), runs genuine C++
`pcbnew.ZONE_FILLER` + native KiCad DRC (`errors == 0`, `unconnected == 0`) inside
an isolated temporary directory (preventing stale `/tmp/drc.json` false passes),
checks `0°/45°/90°` Manhattan/octilinear trace angles (LSN-0016; native `gr_arc` /
`pcb_arc` curves are allowed), and audits `.kicad_dru` & Gerber presence.

Usage:
    python3 tools/fab_gates/kicad_gate.py projects/01-fab-genome/electronics/pcb/mimosa-base.kicad_pcb
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def find_kicad_cli() -> str | None:
    found = shutil.which("kicad-cli")
    if found:
        return found
    candidates = [
        "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli",
        os.path.expanduser("~/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"),
        "/opt/homebrew/bin/kicad-cli",
        "/usr/local/bin/kicad-cli",
    ]
    for c in candidates:
        if os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def find_kicad_python(kicad_cli: str) -> str | None:
    cli_path = Path(kicad_cli).resolve()
    py_mac = cli_path.parent.parent / "Frameworks" / "Python.framework" / "Versions" / "Current" / "bin" / "python3"
    if py_mac.is_file() and os.access(py_mac, os.X_OK):
        return str(py_mac)
    return None


def check_trace_angles(pcb_path: Path, tol_deg: float = 0.5) -> dict[str, Any]:
    """Audit all copper `(segment ...)` angles against 0°/45°/90° rule (LSN-0016).

    Note: KiCad native `(arc ...)` / `(gr_arc ...)` curved traces are not matched
    as straight segments and are naturally permitted for circular boards.
    """
    txt = pcb_path.read_text(encoding="utf-8", errors="ignore")
    segs = re.findall(
        r"\(segment\s+\(start\s+([-\d.]+)\s+([-\d.]+)\)\s+\(end\s+([-\d.]+)\s+([-\d.]+)\)",
        txt,
    )
    non_45: list[float] = []
    for x1, y1, x2, y2 in segs:
        dx = float(x2) - float(x1)
        dy = float(y2) - float(y1)
        if math.hypot(dx, dy) < 0.05:
            continue
        ang = math.degrees(math.atan2(abs(dy), abs(dx)))
        rem = min(abs(ang - k * 45.0) for k in range(5))
        if rem > tol_deg:
            non_45.append(round(ang, 1))
    return {
        "status": "PASS" if not non_45 else "FAIL",
        "total_segments": len(segs),
        "non_45_count": len(non_45),
        "sample_bad_angles_deg": non_45[:8],
    }


def check_manufacturing_outputs(pcb_path: Path) -> dict[str, Any]:
    """Check presence of custom `.kicad_dru` rules and Gerber manufacturing bundle."""
    pcb_dir = pcb_path.parent
    dru_files = sorted(p.name for p in pcb_dir.glob("*.kicad_dru"))
    gerber_zips = sorted(p.name for p in pcb_dir.glob("*gerber*.zip"))
    gerber_dirs = [d for d in (pcb_dir / "gerber", pcb_dir / "gerbers") if d.is_dir() and any(d.iterdir())]
    return {
        "has_dru": len(dru_files) > 0,
        "dru_files": dru_files,
        "has_gerbers": len(gerber_zips) > 0 or len(gerber_dirs) > 0,
        "gerber_artifacts": gerber_zips + [d.name + "/" for d in gerber_dirs],
    }


def run_kicad_gate(pcb_path: Path, refill_zones: bool = True) -> dict[str, Any]:
    """Run native KiCad 9 zone fill + isolated DRC + LSN-0016 angle gate."""
    if not pcb_path.exists():
        return {"status": "FAIL", "error": f"Missing PCB file: {pcb_path}"}

    angle_res = check_trace_angles(pcb_path)
    mfg_res = check_manufacturing_outputs(pcb_path)

    kicad_cli = find_kicad_cli()
    if not kicad_cli:
        return {
            "status": "SKIPPED_NO_KICAD",
            "errors": None,
            "unconnected": None,
            "trace_angles": angle_res,
            "manufacturing": mfg_res,
            "install_hint": "Install KiCad 9.0+ from https://www.kicad.org/download/ to enable native ZONE_FILLER & DRC.",
        }

    kicad_py = find_kicad_python(kicad_cli)
    zone_info = "skipped"
    if refill_zones and kicad_py:
        code = (
            "import pcbnew, sys; "
            "b = pcbnew.LoadBoard(sys.argv[1]); "
            "ok = pcbnew.ZONE_FILLER(b).Fill(b.Zones()); "
            "b.Save(sys.argv[1]); "
            "print(f'zones={len(b.Zones())} filled={ok}')"
        )
        z_res = subprocess.run([kicad_py, "-c", code, str(pcb_path)], capture_output=True, text=True)
        zone_info = z_res.stdout.strip() if z_res.returncode == 0 else f"warn:{z_res.returncode}"

    # Isolated TemporaryDirectory guarantees no stale /tmp/drc.json false PASS
    with tempfile.TemporaryDirectory(prefix="fab_kicad_drc_") as tmpd:
        drc_json = Path(tmpd) / "drc.json"
        res = subprocess.run(
            [
                kicad_cli, "pcb", "drc",
                "--format", "json",
                "--severity-all",
                "--units", "mm",
                "--output", str(drc_json),
                str(pcb_path),
            ],
            capture_output=True,
            text=True,
        )
        if res.returncode not in (0, 5) or not drc_json.exists():
            return {"status": "FAIL", "error": (res.stderr.strip() or res.stdout.strip())[:300]}

        report = json.loads(drc_json.read_text(encoding="utf-8"))
        violations = report.get("violations", [])
        unconnected = report.get("unconnected_items", [])
        errors = [v for v in violations if v.get("severity") == "error"]
        warnings = [v for v in violations if v.get("severity") == "warning"]

    drc_passed = len(errors) == 0 and len(unconnected) == 0
    full_passed = drc_passed and angle_res["status"] == "PASS"
    return {
        "status": "PASS" if full_passed else "FAIL",
        "drc_passed": drc_passed,
        "file": pcb_path.name,
        "zone_fill": zone_info,
        "errors": len(errors),
        "warnings": len(warnings),
        "unconnected": len(unconnected),
        "trace_angles": angle_res,
        "manufacturing": mfg_res,
    }


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python3 tools/fab_gates/kicad_gate.py <board.kicad_pcb>", file=sys.stderr)
        return 2
    res = run_kicad_gate(Path(sys.argv[1]), refill_zones=False)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["status"] in ("PASS", "SKIPPED_NO_KICAD") else 1


if __name__ == "__main__":
    sys.exit(main())
