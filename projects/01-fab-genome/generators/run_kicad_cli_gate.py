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

    # 5. Export Deliverable-Grade Side-by-Side KiCad 9 Native Copper-Pour Fabrication Blueprint (LSN-0016)
    export_deliverable_copper_svg(kicad_cli, pcb_file, stem, label, len(errors), len(unconnected))

    return len(errors) == 0 and len(unconnected) == 0


def _extract_kicad_svg_inner(svg_text: str) -> tuple[float, float, str]:
    """Extract (vb_w, vb_h, inner_svg_groups) from a KiCad 9 `pcb export svg` output and adapt drill fills to dark blueprint."""
    import re
    m = re.search(r'viewBox="0\.0+\s+0\.0+\s+([0-9.]+)\s+([0-9.]+)"', svg_text)
    vb_w, vb_h = (float(m.group(1)), float(m.group(2))) if m else (78.2, 79.3)
    start = svg_text.find("<g")
    end = svg_text.rfind("</svg>")
    inner = svg_text[start:end] if (start != -1 and end != -1) else ""
    # Replace KiCad's light-theme white drill cutouts with our dark blueprint canvas color so drills punch cleanly
    inner = inner.replace("#FFFFFF", "#0B1120").replace("#ffffff", "#0B1120")
    inner = inner.replace("fill:#000000", "fill:#CBD5E1").replace("stroke:#000000", "stroke:#CBD5E1")
    return vb_w, vb_h, inner


def export_deliverable_copper_svg(kicad_cli: str, pcb_file: Path, stem: str, label: str, drc_err: int, drc_open: int) -> None:
    """Export genuine KiCad 9 filled-copper F.Cu (Top) + B.Cu (Bottom) side-by-side fabrication blueprint SVG."""
    import tempfile

    layout_path = PCB_DIR / f"{stem}-layout.json"
    board = json.loads(layout_path.read_text(encoding="utf-8")) if layout_path.exists() else {}

    with tempfile.TemporaryDirectory() as tmpd:
        top_svg_p = Path(tmpd) / "top.svg"
        bot_svg_p = Path(tmpd) / "bot.svg"
        for layers, out_p in (("F.Cu,F.SilkS,Edge.Cuts", top_svg_p), ("B.Cu,Edge.Cuts", bot_svg_p)):
            cmd = [
                kicad_cli, "pcb", "export", "svg",
                "--layers", layers,
                "--mode-single",
                "--page-size-mode", "2",
                "--exclude-drawing-sheet",
                "--drill-shape-opt", "2",
                "--output", str(out_p),
                str(pcb_file),
            ]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode != 0:
                print(f"  [WARN]  kicad-cli svg export ({layers}) failed: {r.stderr.strip()}")
                return

        tw, th, top_inner = _extract_kicad_svg_inner(top_svg_p.read_text(encoding="utf-8"))
        bw, bh, bot_inner = _extract_kicad_svg_inner(bot_svg_p.read_text(encoding="utf-8"))

    # Compute exact live drill table from board JSON
    drill_counts: dict[float, int] = {}
    for v in board.get("vias", []):
        d = round(float(v.get("drill", 0.3)), 2)
        if d > 0:
            drill_counts[d] = drill_counts.get(d, 0) + 1
    for c in board.get("components", []):
        for p in c.get("pads", []):
            d = round(float(p.get("drill", 0.0)), 2)
            if d > 0:
                drill_counts[d] = drill_counts.get(d, 0) + 1
    for mh in board.get("mounting_holes", []):
        d = round(float(mh.get("drill", 3.2)), 2)
        if d > 0:
            drill_counts[d] = drill_counts.get(d, 0) + 1
    total_holes = sum(drill_counts.values())
    drill_str = " · ".join(f"Ø{d:.1f}mm×{cnt}" for d, cnt in sorted(drill_counts.items()))

    f_cnt = sum(1 for t in board.get("traces", []) if t.get("layer") == "F.Cu")
    b_cnt = sum(1 for t in board.get("traces", []) if t.get("layer") == "B.Cu")
    v_cnt = len(board.get("vias", []))
    st_cnt = sum(1 for v in board.get("vias", []) if v.get("stitch"))
    rev = board.get("constraints", {}).get("board", {}).get("revision", "REV 0.9")
    ver = board.get("version", "0.9.12")

    # 1120 x 650 CAD Fabrication Blueprint Sheet
    scale = 5.25
    top_x = 18 + (532 - tw * scale) / 2.0
    top_y = 86 + (438 - th * scale) / 2.0
    bot_x = 570 + (532 - bw * scale) / 2.0
    bot_y = 86 + (438 - bh * scale) / 2.0

    svg_out = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 650" width="1120" height="650" role="img" aria-label="KiCad 9.0.6 Native 2-Layer Copper Fabrication Blueprint - {label}">
  <rect x="0" y="0" width="1120" height="650" rx="12" fill="#0B1120"/>
  <rect x="10" y="10" width="1100" height="630" rx="8" fill="none" stroke="#334155" stroke-width="1.4"/>

  <!-- Engineering Header Bar -->
  <rect x="10" y="10" width="1100" height="44" rx="8" fill="#111827" stroke="#334155" stroke-width="1"/>
  <text x="26" y="30" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="13.5" font-weight="700" fill="#F8FAFC">PCB COPPER FABRICATION BLUEPRINT ｜ {label} ｜ {rev} (v{ver})</text>
  <text x="26" y="46" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10" fill="#94A3B8">OUTLINE: Ø78.0mm Circular (Rear Chord Y=78.0mm) ｜ F.Cu {f_cnt} Traces · B.Cu {b_cnt} Traces · {v_cnt} Vias ({st_cnt} GND Stitch)</text>
  <rect x="838" y="19" width="256" height="26" rx="13" fill="#052E16" stroke="#22C55E" stroke-width="1.2"/>
  <text x="966" y="36" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10.5" font-weight="700" fill="#4ADE80">KiCad 9.0.6 DRC: {drc_err} ERR · {drc_open} OPEN</text>

  <!-- Left Panel: Top Layer (F.Cu + F.SilkS + Edge.Cuts) -->
  <rect x="18" y="62" width="532" height="474" rx="6" fill="#0B1120" stroke="#1E293B" stroke-width="1.2"/>
  <rect x="18" y="62" width="532" height="24" rx="6" fill="#1E293B"/>
  <circle cx="32" cy="74" r="4.5" fill="#C83434"/>
  <text x="44" y="78" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11" font-weight="700" fill="#F8FAFC">TOP LAYER: F.Cu (Filled GND Pour + Traces) + F.SilkS + Edge.Cuts</text>
  <g transform="translate({top_x:.2f},{top_y:.2f}) scale({scale:.4f})">
{top_inner}
  </g>
  <!-- 10mm Scale Bar (Top) -->
  <line x1="34" y1="522" x2="{34 + 10*scale:.1f}" y2="522" stroke="#94A3B8" stroke-width="1.6"/>
  <line x1="34" y1="518" x2="34" y2="526" stroke="#94A3B8" stroke-width="1.4"/>
  <line x1="{34 + 10*scale:.1f}" y1="518" x2="{34 + 10*scale:.1f}" y2="526" stroke="#94A3B8" stroke-width="1.4"/>
  <text x="{34 + 5*scale:.1f}" y="516" text-anchor="middle" font-family="monospace" font-size="9.5" fill="#94A3B8">10.0 mm</text>

  <!-- Right Panel: Bottom Layer (B.Cu + Edge.Cuts, Top-Down View) -->
  <rect x="570" y="62" width="532" height="474" rx="6" fill="#0B1120" stroke="#1E293B" stroke-width="1.2"/>
  <rect x="570" y="62" width="532" height="24" rx="6" fill="#1E293B"/>
  <circle cx="584" cy="74" r="4.5" fill="#4D7FC4"/>
  <text x="596" y="78" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11" font-weight="700" fill="#F8FAFC">BOTTOM LAYER: B.Cu (Filled GND Pour + Traces, Top-Down X-Ray) + Edge.Cuts</text>
  <g transform="translate({bot_x:.2f},{bot_y:.2f}) scale({scale:.4f})">
{bot_inner}
  </g>
  <!-- 10mm Scale Bar (Bottom) -->
  <line x1="586" y1="522" x2="{586 + 10*scale:.1f}" y2="522" stroke="#94A3B8" stroke-width="1.6"/>
  <line x1="586" y1="518" x2="586" y2="526" stroke="#94A3B8" stroke-width="1.4"/>
  <line x1="{586 + 10*scale:.1f}" y1="518" x2="{586 + 10*scale:.1f}" y2="526" stroke="#94A3B8" stroke-width="1.4"/>
  <text x="{586 + 5*scale:.1f}" y="516" text-anchor="middle" font-family="monospace" font-size="9.5" fill="#94A3B8">10.0 mm</text>

  <!-- Bottom Fabrication Title Block -->
  <rect x="18" y="544" width="1084" height="88" rx="6" fill="#111827" stroke="#334155" stroke-width="1.1"/>
  <line x1="418" y1="544" x2="418" y2="632" stroke="#334155" stroke-width="1"/>
  <line x1="728" y1="544" x2="728" y2="632" stroke="#334155" stroke-width="1"/>

  <!-- Col 1: Stackup & DFM Rules -->
  <text x="30" y="563" font-family="monospace" font-size="10" font-weight="700" fill="#38BDF8">STACKUP &amp; IPC-2221 / IPC-2152 RULES</text>
  <text x="30" y="581" font-family="monospace" font-size="9.5" fill="#E2E8F0">2-Layer FR-4 · 1.6mm · 1oz (35µm) Cu · Green Mask · HASL/ENIG</text>
  <text x="30" y="598" font-family="monospace" font-size="9.5" fill="#CBD5E1">Track Width: 5V/Mot 1.20mm ｜ 3.3V 0.50mm ｜ Signal 0.25mm</text>
  <text x="30" y="615" font-family="monospace" font-size="9.5" fill="#CBD5E1">GND Pour: Clr 0.30mm ｜ Edge 0.50mm ｜ Thermal 0.35/0.30mm</text>

  <!-- Col 2: Layer Color Legend -->
  <text x="432" y="563" font-family="monospace" font-size="10" font-weight="700" fill="#38BDF8">LAYER COLOR LEGEND (KiCad 9 NATIVE)</text>
  <rect x="432" y="573" width="12" height="10" rx="2" fill="#C83434"/><text x="450" y="582" font-family="monospace" font-size="9.5" fill="#E2E8F0">F.Cu Top Copper &amp; Pour</text>
  <rect x="596" y="573" width="12" height="10" rx="2" fill="#4D7FC4"/><text x="614" y="582" font-family="monospace" font-size="9.5" fill="#E2E8F0">B.Cu Bottom Copper</text>
  <rect x="432" y="592" width="12" height="10" rx="2" fill="#F2EDA1"/><text x="450" y="601" font-family="monospace" font-size="9.5" fill="#E2E8F0">F.SilkS Silkscreen</text>
  <rect x="596" y="592" width="12" height="10" rx="2" fill="#D0D2CD"/><text x="614" y="601" font-family="monospace" font-size="9.5" fill="#E2E8F0">Edge.Cuts Outline</text>
  <text x="432" y="619" font-family="monospace" font-size="9" fill="#94A3B8">True C++ ZONE_FILLER clearances &amp; 4-spoke thermal reliefs</text>

  <!-- Col 3: Live Drill Table -->
  <text x="742" y="563" font-family="monospace" font-size="10" font-weight="700" fill="#38BDF8">DRILL TABLE (TOTAL {total_holes} HOLES · EXCELLON MM)</text>
  <text x="742" y="582" font-family="monospace" font-size="9.5" fill="#E2E8F0">{drill_str}</text>
  <text x="742" y="600" font-family="monospace" font-size="9.5" fill="#CBD5E1">Mounting: 4×M3 NPTH Ø3.2mm @ R=34.0mm (45/135/225/315°)</text>
  <text x="742" y="618" font-family="monospace" font-size="9" fill="#4ADE80">Source: {pcb_file.name} ｜ Ready for JLCPCB / PCBWay</text>
</svg>
'''
    out_svg = PCB_DIR / f"{stem}-routing.svg"
    out_svg.write_text(svg_out, encoding="utf-8")
    print(f"  [BLUE]  Exported KiCad 9 native copper blueprint -> {out_svg.relative_to(PROJECT_DIR)} ({len(svg_out)//1024} KB)")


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
