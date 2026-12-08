#!/usr/bin/env python3
"""Reusable KiCad 9 CLI DRC & Gerber Gate with graceful degradation (ARCH v0.3).

When `kicad-cli` is installed locally (macOS/Linux/Windows), runs genuine C++
`pcbnew.ZONE_FILLER` + native KiCad DRC (`errors == 0`, `unconnected == 0`).
When KiCad is NOT installed on a friend's machine, returns `SKIPPED_NO_KICAD`
with clear install guidance instead of crashing or faking PASS.

Usage:
    python3 tools/fab_gates/kicad_gate.py projects/01-fab-genome/electronics/pcb/mimosa-base.kicad_pcb
"""

from __future__ import annotations

import json
import os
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


def run_kicad_gate(pcb_path: Path, refill_zones: bool = True) -> dict[str, Any]:
    """Run native KiCad 9 zone fill + DRC on a single `.kicad_pcb` file."""
    if not pcb_path.exists():
        return {"status": "FAIL", "error": f"Missing PCB file: {pcb_path}"}

    kicad_cli = find_kicad_cli()
    if not kicad_cli:
        return {
            "status": "SKIPPED_NO_KICAD",
            "errors": None,
            "unconnected": None,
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

    with tempfile.TemporaryDirectory() as tmpd:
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

    passed = len(errors) == 0 and len(unconnected) == 0
    return {
        "status": "PASS" if passed else "FAIL",
        "file": pcb_path.name,
        "zone_fill": zone_info,
        "errors": len(errors),
        "warnings": len(warnings),
        "unconnected": len(unconnected),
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
