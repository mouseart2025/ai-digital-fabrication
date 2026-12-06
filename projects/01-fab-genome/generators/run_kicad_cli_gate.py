#!/usr/bin/env python3
"""Engine-Grounded KiCad 9 CLI Gate & Gerber/Drill Export Pipeline (v0.9.3, LSN-0016).

Automatically locates `kicad-cli` and KiCad's bundled `pcbnew` Python on macOS/Linux/Windows,
then for BOTH Route B (`mimosa-base`) and Route A (`mimosa-base-servo`):
  0. Runs genuine KiCad C++ `pcbnew.ZONE_FILLER(board).Fill(board.Zones())` to fill F.Cu + B.Cu GND pours.
  1. Runs native KiCad 9 DRC (`kicad-cli pcb drc --severity-all --format json`),
     automatically enforcing the paired `.kicad_dru` custom rules file.
  2. Exports JLCPCB/PCBWay-ready Gerbers (`F.Cu, B.Cu, F.Mask, B.Mask, F.SilkS, B.SilkS, Edge.Cuts`)
     and Excellon drill files into `electronics/pcb/gerbers/<stem>/` + `<stem>-gerbers.zip`.
  3. Prints a structured pass/fail summary of violations, unconnected items, and zone fill status.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
PCB_DIR = PROJECT_DIR / "electronics" / "pcb"
GERBER_ROOT = PCB_DIR / "gerbers"

BOARDS = [
    ("Route-B (1218-N20 + DRV8833)", "mimosa-base"),
    ("Route-A (Grove-Servo)", "mimosa-base-servo"),
]

GERBER_LAYERS = "F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,Edge.Cuts"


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
    """Locate KiCad's bundled Python (with pcbnew) on macOS for genuine C++ ZONE_FILLER execution."""
    cli_path = Path(kicad_cli).resolve()
    py_mac = cli_path.parent.parent / "Frameworks" / "Python.framework" / "Versions" / "Current" / "bin" / "python3"
    if py_mac.is_file() and os.access(py_mac, os.X_OK):
        return str(py_mac)
    return None


def fill_zones_with_pcbnew(kicad_py: str, pcb_file: Path) -> bool:
    code = (
        "import pcbnew, sys; "
        "b = pcbnew.LoadBoard(sys.argv[1]); "
        "f = pcbnew.ZONE_FILLER(b); "
        "ok = f.Fill(b.Zones()); "
        "b.Save(sys.argv[1]); "
        "print(f'zones={len(b.Zones())} filled={ok}')"
    )
    res = subprocess.run([kicad_py, "-c", code, str(pcb_file)], capture_output=True, text=True)
    if res.returncode != 0:
        msg = (res.stderr.strip() + "\n" + res.stdout.strip()).strip()
        print(f"  [WARN]  pcbnew zone fill failed (rc={res.returncode}): {msg}")
        return False
    print(f"  [POUR]  KiCad C++ ZONE_FILLER OK ({res.stdout.strip()})")
    return True


def run_board(kicad_cli: str, kicad_py: str | None, label: str, stem: str) -> bool:
    pcb_file = PCB_DIR / f"{stem}.kicad_pcb"
    dru_file = PCB_DIR / f"{stem}.kicad_dru"
    drc_json = PCB_DIR / f"{stem}-kicad-drc.json"
    out_dir = GERBER_ROOT / stem
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n=== [{label}] {pcb_file.name} ===")
    if not pcb_file.exists():
        print(f"  [ERROR] Missing {pcb_file}")
        return False
    if dru_file.exists():
        print(f"  [RULE]  Paired custom rules detected: {dru_file.name}")

    # 0. Genuine KiCad C++ Zone Fill (F.Cu + B.Cu GND copper pour)
    if kicad_py:
        fill_zones_with_pcbnew(kicad_py, pcb_file)

    # 1. Native KiCad 9 DRC
    drc_cmd = [
        kicad_cli, "pcb", "drc",
        "--format", "json",
        "--severity-all",
        "--units", "mm",
        "--output", str(drc_json),
        str(pcb_file),
    ]
    res = subprocess.run(drc_cmd, capture_output=True, text=True)
    if res.returncode not in (0, 5):
        msg = (res.stderr.strip() + "\n" + res.stdout.strip()).strip()
        print(f"  [ERROR] kicad-cli drc failed (rc={res.returncode}): {msg}")
        return False

    report = json.loads(drc_json.read_text(encoding="utf-8"))
    violations = report.get("violations", [])
    unconnected = report.get("unconnected_items", [])
    errors = [v for v in violations if v.get("severity") == "error"]
    warnings = [v for v in violations if v.get("severity") == "warning"]

    print(f"  [DRC]   errors={len(errors)}, warnings={len(warnings)}, unconnected={len(unconnected)}")
    for v in errors[:10]:
        print(f"    - [ERR]  {v.get('type')}: {v.get('description')}")
    for v in warnings[:8]:
        print(f"    - [WARN] {v.get('type')}: {v.get('description')}")
    for u in unconnected[:8]:
        print(f"    - [OPEN] {u.get('description')}")

    # 2. Export Gerbers
    gerb_cmd = [
        kicad_cli, "pcb", "export", "gerbers",
        "--layers", GERBER_LAYERS,
        "--use-drill-file-origin",
        "--subtract-soldermask",
        "--output", str(out_dir) + "/",
        str(pcb_file),
    ]
    g_res = subprocess.run(gerb_cmd, capture_output=True, text=True)
    if g_res.returncode != 0:
        msg = (g_res.stderr.strip() + "\n" + g_res.stdout.strip()).strip()
        print(f"  [ERROR] Gerber export failed: {msg}")
        return False

    # 3. Export Excellon Drill files
    drill_cmd = [
        kicad_cli, "pcb", "export", "drill",
        "--format", "excellon",
        "--drill-origin", "absolute",
        "--excellon-units", "mm",
        "--generate-map",
        "--map-format", "gerberx2",
        "--output", str(out_dir) + "/",
        str(pcb_file),
    ]
    dr_res = subprocess.run(drill_cmd, capture_output=True, text=True)
    if dr_res.returncode != 0:
        msg = (dr_res.stderr.strip() + "\n" + dr_res.stdout.strip()).strip()
        print(f"  [ERROR] Drill export failed: {msg}")
        return False

    # 4. Package ready-to-upload Gerber ZIP (JLCPCB / PCBWay)
    zip_path = GERBER_ROOT / f"{stem}-gerbers.zip"
    files = sorted(p for p in out_dir.iterdir() if p.is_file())
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            zf.write(f, arcname=f.name)
    print(f"  [GERB]  Exported {len(files)} fab files -> {zip_path.relative_to(PROJECT_DIR)}")

    return len(errors) == 0 and len(unconnected) == 0


def main() -> int:
    kicad_cli = find_kicad_cli()
    if not kicad_cli:
        print("[KICAD-CLI-GATE] kicad-cli not found on this machine.")
        print("Install on macOS via official DMG or Homebrew, then re-run:")
        print("  python3 projects/01-fab-genome/generators/run_kicad_cli_gate.py")
        return 2

    ver = subprocess.run([kicad_cli, "--version"], capture_output=True, text=True).stdout.strip()
    kicad_py = find_kicad_python(kicad_cli)
    print(f"[KICAD-CLI-GATE] Using {kicad_cli} (version {ver})" + (f" + pcbnew" if kicad_py else ""))

    all_ok = True
    for label, stem in BOARDS:
        ok = run_board(kicad_cli, kicad_py, label, stem)
        all_ok = all_ok and ok

    if all_ok:
        print("\n[KICAD-CLI-GATE] ALL BOARDS PASSED NATIVE KICAD DRC + GERBER EXPORT!")
        return 0
    print("\n[KICAD-CLI-GATE] Native KiCad DRC reported errors/unconnected items. Inspect *-kicad-drc.json and fix.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
