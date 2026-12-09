#!/usr/bin/env python3
"""Shadow Evaluation Orchestrator & Deterministic Code Grader (ARCH v0.6).

Enforces physical answer isolation (`prepare`) and runs objective deterministic
gates (`grade`) using `tools/fab_gates/` to emit `code_grade.json`.

Usage:
    python3 scripts/run_shadow_eval.py list
    python3 scripts/run_shadow_eval.py prepare <case_id> [--run-id <id>]
    python3 scripts/run_shadow_eval.py grade <run_dir>
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from tools.fab_gates import check_stl_watertight, run_dfm_gate, run_kicad_gate, run_schematic_gate, check_html_links, run_firmware_gate
from validate_catalog import validate_catalog

EVAL_ROOT = ROOT / "evals" / "fab-academy-shadow"
CASES_DIR = EVAL_ROOT / "cases"
RUNS_DIR = EVAL_ROOT / "runs"


def _git_head() -> str:
    res = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    return res.stdout.strip() if res.returncode == 0 else "unknown"


def _foundation_version() -> str:
    vf = ROOT / "VERSION"
    return vf.read_text(encoding="utf-8").strip() if vf.exists() else "0.0.0"


def cmd_list() -> int:
    cases = sorted(p.name for p in CASES_DIR.iterdir() if p.is_dir()) if CASES_DIR.exists() else []
    print(f"Available Fab Academy shadow eval cases ({len(cases)}):")
    for cid in cases:
        has_in = (CASES_DIR / cid / "input.md").exists()
        has_ref = (CASES_DIR / cid / "reference_sealed").exists()
        print(f"  - {cid} (input={'OK' if has_in else 'MISSING'}, reference_sealed={'OK' if has_ref else 'MISSING'})")
    return 0


def cmd_prepare(case_id: str, run_id: str | None) -> int:
    case_dir = CASES_DIR / case_id
    input_md = case_dir / "input.md"
    if not input_md.exists():
        print(f"[ERROR] Missing blind input file: {input_md}", file=sys.stderr)
        return 1

    rid = run_id or f"{case_id}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    run_dir = RUNS_DIR / rid
    ws_dir = run_dir / "workspace"
    if run_dir.exists():
        print(f"[ERROR] Run directory already exists: {run_dir.relative_to(ROOT)}", file=sys.stderr)
        return 1

    for sd in ("design/exports", "electronics/pcb", "firmware/src", "generators", "guide"):
        (ws_dir / sd).mkdir(parents=True, exist_ok=True)

    # STRICT ISOLATION: copy ONLY input.md; NEVER copy reference_sealed/!
    shutil.copyfile(input_md, ws_dir / "input.md")
    meta = {
        "case_id": case_id,
        "run_id": rid,
        "foundation_version": _foundation_version(),
        "base_commit": _git_head(),
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "sealed_reference_excluded": True,
    }
    (run_dir / "run_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[SHADOW-PREP] Isolated blind workspace ready: {ws_dir.relative_to(ROOT)}/")
    print("  Builder Agent MUST work strictly inside this workspace and NEVER read reference_sealed/.")
    return 0


def cmd_grade(run_dir: Path) -> int:
    run_dir = run_dir.resolve()
    ws_dir = run_dir / "workspace"
    meta_path = run_dir / "run_meta.json"
    if not ws_dir.exists():
        print(f"[ERROR] Missing workspace directory: {ws_dir}", file=sys.stderr)
        return 1

    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    # 1. Catalog gate
    cat_cnt, cat_errs, _ = validate_catalog()
    cat_res = {"status": "PASS" if not cat_errs else "FAIL", "checked_cards": cat_cnt, "errors": cat_errs}

    # 2. STL watertight + v0.6 DFM topology/normal/overhang gate
    stl_files = sorted((ws_dir / "design" / "exports").glob("*.stl"))
    stl_res = check_stl_watertight(stl_files)
    dfm_res = run_dfm_gate(stl_files)
    stl_summary = {
        "status": stl_res["status"],
        "dfm_status": dfm_res.get("status", "EMPTY"),
        "stl_count": stl_res["stl_count"],
        "open_edges": stl_res["open_edges"],
        "non_manifold_edges": dfm_res.get("non_manifold_edges", 0),
        "winding_mismatches": dfm_res.get("winding_mismatches", 0),
        "all_outward_normals": dfm_res.get("all_outward_normals", False),
        "high_overhang_parts": dfm_res.get("high_overhang_parts", []),
    }

    # 3. KiCad 9 DRC gate (supports multiple boards; graceful degradation if KiCad absent)
    pcb_files = sorted((ws_dir / "electronics" / "pcb").glob("*.kicad_pcb"))
    if not pcb_files:
        kicad_res = {"status": "EMPTY", "boards": []}
    else:
        board_res = [run_kicad_gate(p, refill_zones=True) for p in pcb_files]
        statuses = {r["status"] for r in board_res}
        if "FAIL" in statuses:
            k_status = "FAIL"
        elif statuses == {"PASS"}:
            k_status = "PASS"
        else:
            k_status = "SKIPPED_NO_KICAD"
        kicad_res = {"status": k_status, "boards": board_res}

    # 3b. KiCad 9 Schematic ERC gate (v0.5)
    sch_files = sorted(ws_dir.glob("electronics/**/*.kicad_sch")) + sorted(ws_dir.glob("schematic/*.kicad_sch"))
    sch_files = sorted(set(sch_files))
    if not sch_files:
        sch_res = {"status": "MISSING_SCHEMATIC", "sheets": []}
    else:
        sheet_res = [run_schematic_gate(p) for p in sch_files]
        s_statuses = {r["status"] for r in sheet_res}
        sch_status = "FAIL" if "FAIL" in s_statuses else ("PASS" if s_statuses == {"PASS"} else "SKIPPED_NO_KICAD")
        sch_res = {"status": sch_status, "sheets": sheet_res}

    # 4. Cockpit HTML link gate
    guide_html = ws_dir / "guide" / "index.html"
    html_res = check_html_links(guide_html) if guide_html.exists() else {"status": "EMPTY"}

    # 5. Firmware static & compile gate (v0.4)
    fw_res = run_firmware_gate(ws_dir)

    # Compute deterministic hard score (0-100, Wave 5 upgraded rubric v0.6)
    # Catalog 5 + STL/DFM 25 + KiCad 40 + Cockpit 15 + Firmware/SIL 15 = 100
    score_breakdown = {"catalog": 0, "stl_dfm": 0, "kicad": 0, "cockpit": 0, "firmware": 0}
    if cat_res["status"] == "PASS":
        score_breakdown["catalog"] = 5
    if stl_summary["status"] == "PASS":
        s_pts = 18  # Watertight (open_edges == 0)
        if stl_summary["all_outward_normals"] and stl_summary["winding_mismatches"] == 0:
            s_pts += 4  # Outward normals & consistent winding
        if stl_summary["non_manifold_edges"] == 0:
            s_pts += 3  # Strict 2-manifold (over2 == 0)
        score_breakdown["stl_dfm"] = s_pts
    if kicad_res["boards"]:
        boards = kicad_res["boards"]
        if all(b.get("errors") == 0 and b.get("unconnected") == 0 for b in boards):
            k_pts = 12  # Native KiCad DRC 0 errors + 0 unconnected
            if all(b.get("drill_hazards", 0) == 0 for b in boards):
                k_pts += 5   # 0 holes_co_located & 0 hole_to_hole drill hazards
            if all(b.get("trace_angles", {}).get("status") == "PASS" for b in boards):
                k_pts += 8   # 0°/45°/90° (or arc) AND anti-staircase zigzags <= 8
            if all(b.get("manufacturing", {}).get("has_copper_pour", False) for b in boards):
                k_pts += 3   # At least 1 genuine GND/power copper pour zone
            if all(b.get("manufacturing", {}).get("has_dru") for b in boards):
                k_pts += 2   # Custom .kicad_dru rules file present
            if all(b.get("manufacturing", {}).get("has_gerbers") for b in boards):
                k_pts += 2   # Gerber manufacturing bundle present
            if all(
                b.get("silk_overlaps", 0) == 0
                and b.get("silk_over_copper", 0) == 0
                and b.get("manufacturing", {}).get("has_component_silk_outlines", False)
                for b in boards
            ):
                k_pts += 3   # Clean silkscreen (0 overlap + 0 silk_over_copper + component F.SilkS outlines)
            if sch_res.get("status") == "PASS" and all(
                s.get("has_schematic_svg", False) for s in sch_res.get("sheets", [])
            ):
                k_pts += 5   # Genuine KiCad 9 .kicad_sch + ERC 0 errors + exported schematic SVG
            score_breakdown["kicad"] = k_pts
    if html_res.get("status") == "PASS":
        c_pts = 9   # Zero broken links & zero raw .md links
        tier = html_res.get("cockpit_tier", "static_index")
        if tier == "interactive_3d_pcb":
            c_pts += 6
        elif tier == "interactive_partial":
            c_pts += 3
        score_breakdown["cockpit"] = c_pts
    if fw_res.get("static_sanity_ok"):
        f_pts = 5   # Valid firmware entry point & non-trivial source
        sil_ok = fw_res.get("host_sil_tests", {}).get("status") == "PASS"
        if sil_ok:
            f_pts += 5  # Real C++ SIL host unit tests compiled & passed
        if fw_res.get("compile_status") == "PASS":
            f_pts += 5  # Real MCU compile PASS (PlatformIO / arduino-cli)
        elif fw_res.get("compile_status") == "SKIPPED_NO_TOOLCHAIN" and sil_ok and (fw_res.get("has_platformio_ini") or fw_res.get("has_arduino_entry")):
            f_pts += 5  # Graceful credit when MCU toolchain absent locally AND SIL tests genuinely passed
        score_breakdown["firmware"] = f_pts

    score = sum(score_breakdown.values())

    grade = {
        "case_id": meta.get("case_id", "unknown"),
        "run_id": meta.get("run_id", run_dir.name),
        "foundation_version": _foundation_version(),
        "base_commit": meta.get("base_commit", _git_head()),
        "graded_at": datetime.now().isoformat(timespec="seconds"),
        "critical_errors": [],
        "gates": {
            "catalog_valid": cat_res,
            "stl_watertight": stl_summary,
            "kicad_drc": kicad_res,
            "schematic_erc": sch_res,
            "cockpit_links": html_res,
            "firmware_compile": fw_res,
        },
        "score_breakdown": score_breakdown,
        "hard_score": score,
    }
    out_path = run_dir / "code_grade.json"
    out_path.write_text(json.dumps(grade, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[SHADOW-GRADE] Written {out_path.relative_to(ROOT)} | hard_score={score}/100")
    print(json.dumps(grade["gates"], ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Fab Academy Shadow Eval Orchestrator")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="List available shadow eval cases")
    p_prep = sub.add_parser("prepare", help="Create isolated blind workspace for a case")
    p_prep.add_argument("case_id")
    p_prep.add_argument("--run-id", default=None)
    p_grade = sub.add_parser("grade", help="Run deterministic code graders on a run directory")
    p_grade.add_argument("run_dir")

    args = parser.parse_args()
    if args.cmd == "list":
        return cmd_list()
    if args.cmd == "prepare":
        return cmd_prepare(args.case_id, args.run_id)
    if args.cmd == "grade":
        return cmd_grade(Path(args.run_dir))
    return 2


if __name__ == "__main__":
    sys.exit(main())
