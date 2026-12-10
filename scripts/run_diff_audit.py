#!/usr/bin/env python3
"""Post-grade Agent vs. Human Author (reference_sealed) Diff Audit Packet Generator.

Enforces blind-eval hygiene: refuses to unseal `reference_sealed/summary.md` unless
`code_grade.json` already exists in the run directory (unless `--allow-ungraded` is
explicitly passed). Extracts real Agent engineering telemetry (STL/DFM, KiCad PCB/SCH,
BOM, firmware/SIL, cockpit manifest) alongside the sealed human author summary into
`<run_dir>/diff_packet.md` so Rule 14 knowledge harvesting has 100% grounded evidence.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
CASES_DIR = REPO_ROOT / "evals" / "fab-academy-shadow" / "cases"
RUNS_DIR = REPO_ROOT / "evals" / "fab-academy-shadow" / "runs"


def _load_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _find_files(root: Path, suffixes: tuple[str, ...]) -> List[Path]:
    if not root.exists():
        return []
    found: List[Path] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if any(part.startswith(".") or part == "__pycache__" for part in p.parts):
            continue
        if p.suffix.lower() in suffixes:
            found.append(p)
    return found


def _extract_bom_rows(workspace: Path) -> tuple[Optional[Path], List[List[str]]]:
    candidates = [
        p
        for p in _find_files(workspace, (".csv",))
        if "bom" in p.name.lower()
    ]
    if not candidates:
        return None, []
    bom_path = candidates[0]
    rows: List[List[str]] = []
    try:
        with bom_path.open("r", encoding="utf-8", errors="replace", newline="") as f:
            reader = csv.reader(f)
            for idx, row in enumerate(reader):
                if idx >= 40:
                    break
                if any(cell.strip() for cell in row):
                    rows.append([c.strip() for c in row])
    except Exception:
        return bom_path, []
    return bom_path, rows


def _extract_cockpit_summary(workspace: Path) -> Dict[str, Any]:
    manifest_candidates = [
        workspace / "guide" / "cockpit-manifest.json",
        workspace / "cockpit-manifest.json",
    ]
    manifest_path = next((p for p in manifest_candidates if p.is_file()), None)
    if not manifest_path:
        return {}
    data = _load_json(manifest_path)
    if not data:
        return {}
    parts = data.get("parts") or []
    hw_items = data.get("hardware_items") or []
    steps = data.get("assembly_steps") or []
    ctx_vols = data.get("context_volumes") or []
    return {
        "manifest_rel": str(manifest_path.relative_to(workspace)),
        "title": data.get("title") or data.get("project_title") or "",
        "subtitle": data.get("subtitle") or "",
        "part_count": len(parts),
        "parts": [
            {
                "name": p.get("name") or p.get("id") or "unnamed",
                "file": p.get("file") or p.get("stl") or "",
                "category": p.get("category") or "",
                "step": p.get("step"),
            }
            for p in parts
        ],
        "hardware_item_count": len(hw_items),
        "hardware_items": [
            (h.get("name") or h.get("part") or str(h)) if isinstance(h, dict) else str(h)
            for h in hw_items[:20]
        ],
        "assembly_step_count": len(steps),
        "context_volume_count": len(ctx_vols),
    }


def _summarize_grade(grade: Optional[Dict[str, Any]]) -> List[str]:
    if not grade:
        return ["- （未找到 `code_grade.json`）"]
    lines: List[str] = []
    score = grade.get("hard_score", "N/A")
    max_score = grade.get("max_score", 100)
    rubric = grade.get("rubric_version") or grade.get("foundation_version") or "unknown"
    lines.append(f"- **Hard Score**: `{score}/{max_score}` (rubric/foundation: `{rubric}`)")
    checks = grade.get("checks") or {}
    if isinstance(checks, dict):
        for name, detail in checks.items():
            if isinstance(detail, dict):
                status = detail.get("status") or detail.get("pass") or ""
                pts = detail.get("score")
                max_pts = detail.get("max_score")
                pts_str = f" ({pts}/{max_pts})" if pts is not None and max_pts is not None else ""
                extras = []
                for key in (
                    "stl_count",
                    "dfm_status",
                    "open_edges",
                    "non_manifold_edges",
                    "high_overhang_parts",
                    "errors",
                    "warnings",
                    "unconnected",
                    "drill_hazards",
                    "silk_overlaps",
                    "total_segments",
                    "staircase_zigzags",
                    "zones",
                    "sil_status",
                    "links_checked",
                ):
                    if key in detail:
                        extras.append(f"{key}={detail[key]}")
                extra_str = f" — {', '.join(extras)}" if extras else ""
                lines.append(f"- **{name}**: `{status}`{pts_str}{extra_str}")
            else:
                lines.append(f"- **{name}**: `{detail}`")
    return lines


def _extract_design_headings(workspace: Path) -> List[str]:
    docs = [
        p
        for p in _find_files(workspace, (".md",))
        if p.name.lower() in ("prd.md", "readme.md", "architecture.md", "design-notes.md", "summary.md")
    ]
    out: List[str] = []
    for doc in docs[:4]:
        rel = doc.relative_to(workspace)
        try:
            text = doc.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        headings = [ln.strip() for ln in text.splitlines() if ln.strip().startswith("#")][:8]
        if headings:
            out.append(f"- `{rel}`: " + " / ".join(h.lstrip("# ").strip() for h in headings))
    return out


def build_diff_packet(run_dir: Path, out_path: Optional[Path] = None, allow_ungraded: bool = False) -> Path:
    run_dir = run_dir.resolve()
    meta_path = run_dir / "run_meta.json"
    grade_path = run_dir / "code_grade.json"

    meta = _load_json(meta_path)
    if not meta:
        raise FileNotFoundError(f"Missing or invalid run_meta.json in {run_dir}")

    grade = _load_json(grade_path)
    if not grade and not allow_ungraded:
        raise RuntimeError(
            f"Refusing to unseal reference_sealed/ before grading: {grade_path} not found. "
            "Run `python3 scripts/run_shadow_eval.py grade <run_dir>` first."
        )

    case_id = meta.get("case_id")
    if not case_id:
        raise ValueError(f"run_meta.json in {run_dir} has no case_id")

    sealed_path = CASES_DIR / case_id / "reference_sealed" / "summary.md"
    if not sealed_path.is_file():
        raise FileNotFoundError(f"Sealed reference not found: {sealed_path}")

    sealed_text = sealed_path.read_text(encoding="utf-8", errors="replace").strip()
    workspace = run_dir / "workspace"

    stls = _find_files(workspace, (".stl",))
    steps = _find_files(workspace, (".step", ".stp"))
    pcbs = _find_files(workspace, (".kicad_pcb",))
    schs = _find_files(workspace, (".kicad_sch",))
    fws = _find_files(workspace, (".ino", ".cpp", ".h", ".hpp", ".c", ".py"))
    fw_code = [p for p in fws if "firmware" in [part.lower() for part in p.parts]]
    bom_path, bom_rows = _extract_bom_rows(workspace)
    cockpit = _extract_cockpit_summary(workspace)
    design_headings = _extract_design_headings(workspace)

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    md: List[str] = [
        f"# Diff Audit Packet｜`{meta.get('run_id', run_dir.name)}` vs. `{case_id}`",
        "",
        f"- Generated: `{now_str}`",
        f"- Run Dir: `{run_dir.relative_to(REPO_ROOT)}`",
        f"- Case ID: `{case_id}`",
        f"- Foundation Version: `{meta.get('foundation_version', 'pre-0.6')}` (base commit: `{meta.get('base_commit', 'unknown')}`)",
        f"- Sealed Reference Source: `{sealed_path.relative_to(REPO_ROOT)}`",
        "",
        "## 1. Agent 客观评分快照（`code_grade.json`）",
        "",
        *_summarize_grade(grade),
        "",
        "## 2. Agent 实际交付资产清点（`workspace/`）",
        "",
        f"- **3D 模型**: {len(stls)} 个 STL" + (f"，{len(steps)} 个 STEP" if steps else ""),
        f"- **电子设计**: {len(schs)} 个 `.kicad_sch`，{len(pcbs)} 个 `.kicad_pcb`",
        f"- **固件文件**: {len(fw_code)} 个源码/测试文件",
    ]

    if cockpit:
        md.append(
            f"- **驾驶舱 Manifest** (`{cockpit['manifest_rel']}`): "
            f"`{cockpit['title']}` — {cockpit['part_count']} 零件 / "
            f"{cockpit['hardware_item_count']} 外购件 / "
            f"{cockpit['assembly_step_count']} 装配步骤 / "
            f"{cockpit['context_volume_count']} 参考壳"
        )
        if cockpit["parts"]:
            md.append("")
            md.append("### 2.1 结构零件清单")
            md.append("")
            for part in cockpit["parts"]:
                step_tag = f" [Step {part['step']}]" if part.get("step") is not None else ""
                cat_tag = f" ({part['category']})" if part.get("category") else ""
                md.append(f"- `{part['name']}`{cat_tag}{step_tag} — `{part['file']}`")
        if cockpit["hardware_items"]:
            md.append("")
            md.append("### 2.2 驾驶舱声明外购件")
            md.append("")
            for hw in cockpit["hardware_items"]:
                md.append(f"- {hw}")
    elif stls:
        md.append("")
        md.append("### 2.1 STL 文件列表")
        md.append("")
        for stl in stls[:25]:
            md.append(f"- `{stl.relative_to(workspace)}` ({stl.stat().st_size:,} B)")

    if fw_code:
        md.append("")
        md.append("### 2.3 固件与测试文件")
        md.append("")
        for fp in fw_code[:20]:
            md.append(f"- `{fp.relative_to(workspace)}`")

    if bom_path and bom_rows:
        md.append("")
        md.append(f"### 2.4 BOM 摘要（`{bom_path.relative_to(workspace)}`）")
        md.append("")
        header = bom_rows[0]
        md.append("| " + " | ".join(header) + " |")
        md.append("|" + "|".join("---" for _ in header) + "|")
        for row in bom_rows[1:25]:
            padded = row + [""] * max(0, len(header) - len(row))
            md.append("| " + " | ".join(padded[: len(header)]) + " |")

    if design_headings:
        md.append("")
        md.append("### 2.5 设计文档大纲")
        md.append("")
        md.extend(design_headings)

    md.extend(
        [
            "",
            "## 3. 人类作者已解封参考（`reference_sealed/summary.md`）",
            "",
            sealed_text,
            "",
            "## 4. 四象限对标工作区（请按 `templates/diff-report.md` 提炼至 `knowledge/`）",
            "",
            "- **象限 A｜Human Wins（人类踩出的物理世界真经验）**: 待分析",
            "- **象限 B｜Agent Wins（底座确定性工程消除的返工）**: 待分析",
            "- **象限 C｜Shared Hard Problems（双方共同硬骨头）**: 待分析",
            "- **象限 D｜Outdated Human Practices（人类妥协做法，勿盲目模仿）**: 待分析",
            "",
        ]
    )

    target = out_path.resolve() if out_path else (run_dir / "diff_packet.md")
    target.write_text("\n".join(md), encoding="utf-8")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Unseal reference_sealed/ after grading and build Agent-vs-Human diff_packet.md."
    )
    parser.add_argument("run_dirs", nargs="*", help="One or more run directories under evals/fab-academy-shadow/runs/")
    parser.add_argument("--all", action="store_true", help="Audit all graded runs with sealed references")
    parser.add_argument("--out", type=Path, default=None, help="Custom output path (single run_dir only)")
    parser.add_argument("--allow-ungraded", action="store_true", help="Allow auditing a run without code_grade.json")
    args = parser.parse_args()

    targets: List[Path] = []
    if args.all:
        for child in sorted(RUNS_DIR.iterdir()):
            if child.is_dir() and (child / "run_meta.json").is_file() and (child / "code_grade.json").is_file():
                targets.append(child)
    else:
        for raw in args.run_dirs:
            p = Path(raw)
            if not p.is_absolute():
                p = REPO_ROOT / p
            targets.append(p)

    if not targets:
        parser.print_help()
        return 1

    if args.out and len(targets) > 1:
        print("Error: --out can only be used with a single run_dir.", file=sys.stderr)
        return 2

    ok = 0
    for run_dir in targets:
        try:
            packet = build_diff_packet(run_dir, out_path=args.out, allow_ungraded=args.allow_ungraded)
            rel = packet.relative_to(REPO_ROOT) if packet.is_relative_to(REPO_ROOT) else packet
            print(f"[OK] {run_dir.name} -> {rel} ({packet.stat().st_size:,} B)")
            ok += 1
        except Exception as exc:
            print(f"[SKIP/ERR] {run_dir.name}: {exc}", file=sys.stderr)

    return 0 if ok > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
