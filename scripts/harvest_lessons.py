#!/usr/bin/env python3
"""Stage 5B Knowledge Harvester for ai-digital-fabrication (v1.1).

Reads a project's `log/pitfalls.yaml` (supports both `fab-pitfalls/v1` nested
`entries:` schema with `invariant_rule.{statement,kind,check,automatable}` +
`detected_by`, and legacy flat `pitfalls:` schema), filters out `project_only` /
`template` entries, groups reusable `repo_candidate` entries by `target_asset`
(`lesson` | `catalog` | `gate` | `template` | `cockpit`), and supports two
human-in-the-loop submission paths:
  1. `--bundle [out.md]`: Generate a self-contained GitHub Issue / PR contribution
     bundle at `<project_dir>/releases/repo-contribution-bundle.md` (zero Git barrier).
  2. `--write-lessons`: Generate schema-compliant `knowledge/lessons/LSN-XXXX-*.md`
     drafts directly in the main repo (passing `scripts/validate_repo.py`).

Uses PyYAML if installed, with a zero-dependency stdlib fallback parser.

Usage:
    python3 scripts/harvest_lessons.py projects/03-knob-light-pomodoro
    python3 scripts/harvest_lessons.py /path/to/project --bundle
    python3 scripts/harvest_lessons.py projects/03-knob-light-pomodoro --write-lessons --ids PIT-001,PIT-003 --check
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
LESSONS_DIR = ROOT / "knowledge" / "lessons"
VALID_TARGET_ASSETS = ("gate", "lesson", "cockpit", "template", "catalog")


def _unquote(val: str) -> str:
    v = val.strip()
    if len(v) >= 2 and ((v[0] == '"' and v[-1] == '"') or (v[0] == "'" and v[-1] == "'")):
        return v[1:-1]
    return v


def _fallback_parse_pitfalls_yaml(text: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Zero-dependency fallback parser supporting flat `pitfalls:`, nested `entries:`, and block scalars (`>`, `>-`, `|`, `|-`)."""
    meta: dict[str, Any] = {}
    items: list[dict[str, Any]] = []
    in_list = False
    cur: dict[str, Any] | None = None
    sub_key: str | None = None
    block_target: tuple[dict[str, Any], str, int, str] | None = None
    block_lines: list[str] = []

    def _flush_block() -> None:
        nonlocal block_target, block_lines
        if block_target is not None:
            container, bkey, _bindent, bstyle = block_target
            sep = "\n" if bstyle.startswith("|") else " "
            container[bkey] = sep.join(line.strip() for line in block_lines if line.strip())
            block_target = None
            block_lines = []

    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        indent = len(raw_line) - len(raw_line.lstrip(" "))

        if block_target is not None:
            if not stripped:
                block_lines.append("")
                continue
            if indent > block_target[2]:
                block_lines.append(stripped)
                continue
            _flush_block()

        if not stripped or stripped.startswith("#"):
            continue

        if not in_list:
            if stripped in ("pitfalls:", "entries:") or stripped.startswith(("pitfalls:", "entries:")):
                in_list = True
                continue
            if indent == 0 and ":" in stripped:
                k, v = stripped.split(":", 1)
                meta[k.strip()] = _unquote(v)
            continue

        if stripped.startswith("- "):
            if cur:
                items.append(cur)
            cur = {}
            sub_key = None
            rest = stripped[2:].strip()
            if ":" in rest:
                k, v = rest.split(":", 1)
                cur[k.strip()] = _unquote(v)
        elif cur is not None:
            if ":" in stripped and not stripped.startswith(("http://", "https://")):
                k, v = stripped.split(":", 1)
                key = k.strip()
                val = v.strip()
                if val and val[0] not in ('"', "'") and " #" in val:
                    val = val.split(" #", 1)[0].strip()
                if key == "invariant_rule" and not val:
                    cur["invariant_rule"] = {}
                    sub_key = "invariant_rule"
                elif sub_key == "invariant_rule" and indent >= 6 and isinstance(cur.get("invariant_rule"), dict):
                    if val in (">", ">-", ">+", "|", "|-", "|+"):
                        block_target = (cur["invariant_rule"], key, indent, val)
                        block_lines = []
                    else:
                        cur["invariant_rule"][key] = _unquote(val)
                else:
                    sub_key = None
                    if val in (">", ">-", ">+", "|", "|-", "|+"):
                        block_target = (cur, key, indent, val)
                        block_lines = []
                    else:
                        cur[key] = _unquote(val)

    _flush_block()
    if cur:
        items.append(cur)
    return meta, items


def _normalize_entry(raw: dict[str, Any]) -> dict[str, Any]:
    ir = raw.get("invariant_rule", "")
    if isinstance(ir, dict):
        ir_stmt = " ".join(str(ir.get("statement", "")).split())
        ir_kind = str(ir.get("kind", "")).strip()
        ir_check = str(ir.get("check", "")).strip()
        ir_auto = bool(ir.get("automatable", False))
    else:
        ir_stmt = " ".join(str(ir).split())
        ir_kind = ""
        ir_check = ""
        ir_auto = False

    def _clean(v: Any) -> str:
        return " ".join(str(v or "").split())

    title = _clean(raw.get("title")) or _clean(raw.get("symptom"))
    ev_raw = _clean(raw.get("evidence")) or "E1"
    ev_grade = ev_raw.upper() if ev_raw.upper() in {"E0", "E1", "E2", "E3"} else "E1"

    return {
        "id": _clean(raw.get("id")) or "PIT-???",
        "stage": _clean(raw.get("stage")),
        "title": title,
        "date": _clean(raw.get("date")),
        "status": _clean(raw.get("status")) or "open",
        "symptom": _clean(raw.get("symptom")),
        "root_cause": _clean(raw.get("root_cause")),
        "fix": _clean(raw.get("fix")),
        "invariant_statement": ir_stmt,
        "invariant_kind": ir_kind,
        "invariant_check": ir_check,
        "invariant_automatable": ir_auto,
        "scope": _clean(raw.get("scope")) or "project_only",
        "target_asset": (_clean(raw.get("target_asset")) or "lesson").lower(),
        "target_path": _clean(raw.get("target_path")),
        "evidence_grade": ev_grade,
        "evidence_detail": ev_raw,
        "detected_by": _clean(raw.get("detected_by")) or "agent_gate",
    }


def parse_pitfalls_yaml(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    text = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text) or {}
        if isinstance(data, dict):
            raw_list = data.get("entries") or data.get("pitfalls") or []
            meta = {k: v for k, v in data.items() if k not in ("entries", "pitfalls")}
            return meta, [_normalize_entry(x) for x in raw_list if isinstance(x, dict)]
    except Exception:
        pass
    meta, raw_list = _fallback_parse_pitfalls_yaml(text)
    return meta, [_normalize_entry(x) for x in raw_list if isinstance(x, dict)]


def next_lsn_number(lessons_dir: Path = LESSONS_DIR) -> int:
    max_num = 0
    if lessons_dir.exists():
        for p in lessons_dir.glob("LSN-*.md"):
            m = re.match(r"^LSN-(\d{4})-", p.name)
            if m:
                max_num = max(max_num, int(m.group(1)))
    return max_num + 1


def slugify_ascii(text: str, fallback: str) -> str:
    ascii_only = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if len(ascii_only) >= 4:
        return ascii_only[:48].rstrip("-")
    return fallback.lower()


def filter_candidates(
    items: list[dict[str, Any]],
    include_ids: set[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    candidates: list[dict[str, Any]] = []
    project_only: list[dict[str, Any]] = []
    for it in items:
        if it["status"].lower() == "template":
            continue
        if include_ids and it["id"] not in include_ids:
            continue
        if it["scope"].lower() == "repo_candidate":
            candidates.append(it)
        else:
            project_only.append(it)
    return candidates, project_only


def render_bundle_markdown(
    project_slug: str,
    project_dir: Path,
    candidates: list[dict[str, Any]],
    project_only_count: int,
) -> str:
    today = date.today().isoformat()
    grouped: dict[str, list[dict[str, Any]]] = {k: [] for k in VALID_TARGET_ASSETS}
    other: list[dict[str, Any]] = []
    user_review_hits = [it["id"] for it in candidates if it["detected_by"] == "user_review"]

    for it in candidates:
        ta = it["target_asset"]
        if ta in grouped:
            grouped[ta].append(it)
        else:
            other.append(it)

    summary_bits = [f"{k}: {len(grouped[k])}" for k in VALID_TARGET_ASSETS if grouped[k]]
    lines = [
        f"# 工程经验回流包 · `{project_slug}` ({today})",
        "",
        f"> 由 `scripts/harvest_lessons.py` 从 `{project_dir.name}/log/pitfalls.yaml` 自动提炼。"
        f"共筛选出 **{len(candidates)}** 条 `repo_candidate`（已过滤 {project_only_count} 条 `project_only`）。",
        f"> 资产分布：{' / '.join(summary_bits) if summary_bits else '无'}。"
        + (f" 其中人工盲区抓出（`detected_by: user_review`）：**{', '.join(user_review_hits)}**（优先升级门禁/模板）。" if user_review_hits else ""),
        "",
        "## 一键提交到主仓库（GitHub Issue 通道）",
        "",
        "如未直接向主仓库提 PR，可运行以下命令一键创建结构化反馈 Issue（或直接复制下文到 `Issues → New issue → 03-lesson-or-fabrication-feedback`）：",
        "",
        "```bash",
        f'gh issue create --repo mouseart2025/ai-digital-fabrication '
        f'--title "[Harvest] {project_slug}: {len(candidates)} 条工程避坑经验回流" '
        f'--body-file releases/repo-contribution-bundle.md',
        "```",
        "",
        "## 候选经验分流清单",
        "",
    ]

    asset_titles = {
        "gate": "硬门禁 / 几何断言增强（`tools/fab_gates/` 或 `tools/fab_cad/`）",
        "lesson": "通用工程经验卡（`knowledge/lessons/LSN-XXXX`）",
        "cockpit": "驾驶舱编译器与交付体验（`tools/fab_cockpit/`）",
        "template": "模板与出图提示词改进（`templates/` / `AGENTS.md`）",
        "catalog": "实测器件卡修订（`catalog/seeed-cots/*.yaml`）",
    }

    for key in VALID_TARGET_ASSETS:
        bucket = grouped[key]
        if not bucket:
            continue
        lines.append(f"### {asset_titles[key]}（{len(bucket)} 条）")
        lines.append("")
        for it in bucket:
            meta_tags = [f"`Stage {it['stage']}`" if it["stage"] else "", f"`{it['detected_by']}`"]
            if it["invariant_check"]:
                meta_tags.append(f"check: `{it['invariant_check']}`")
            if it["target_path"]:
                meta_tags.append(f"target: `{it['target_path']}`")
            tag_str = " · ".join(t for t in meta_tags if t)
            lines.append(f"#### {it['id']}｜{it['title']}")
            if tag_str:
                lines.append(f"- **元信息**：{tag_str}")
            lines.append(f"- **现象**：{it['symptom']}")
            lines.append(f"- **根因**：{it['root_cause']}")
            lines.append(f"- **修复与复测**：{it['fix']}")
            lines.append(f"- **可执行不变量**：{it['invariant_statement']}")
            if it["evidence_detail"]:
                lines.append(f"- **证据**：{it['evidence_detail']}")
            lines.append("")

    if other:
        lines.append("### 其他候选经验")
        lines.append("")
        for it in other:
            lines.append(f"- **{it['id']}｜{it['title']}**：{it['invariant_statement']}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def write_lesson_drafts(
    project_slug: str,
    candidates: list[dict[str, Any]],
    lessons_dir: Path = LESSONS_DIR,
) -> list[Path]:
    """Write schema-compliant draft LSN cards for `lesson`-targeted candidates."""
    today = date.today().isoformat()
    next_id = next_lsn_number(lessons_dir)
    created: list[Path] = []
    lessons_dir.mkdir(parents=True, exist_ok=True)

    for it in candidates:
        if it["target_asset"] != "lesson":
            continue
        lsn_id = f"LSN-{next_id:04d}"
        next_id += 1
        pid = it["id"].lower()
        slug_src = it["invariant_check"] or it["target_path"] or it["title"]
        slug = slugify_ascii(slug_src, fallback=f"{project_slug}-{pid}")
        out_path = lessons_dir / f"{lsn_id}-{slug}.md"

        # Downgrade E2/E3 to E1 in draft until verified local relative evidence link is added
        ev = it["evidence_grade"]
        if ev in {"E2", "E3"}:
            ev = "E1"

        title = it["title"].replace('"', "'")
        check_note = f"（关联门禁检查函数：`{it['invariant_check']}`）" if it["invariant_check"] else ""
        content = f"""---
id: {lsn_id}
title: "{title}"
type: lesson
source_experiments: []
source_projects: ["{project_slug}"]
skills: []
applies_to_process: []
applies_to_hardware: []
applies_to_tools: []
lifecycle: draft
evidence: {ev}
created: {today}
last_reused: {today}
supersedes: []
---

# {title}

## 一句话经验

{it['invariant_statement'] or '待补充可执行规则。'}

## 来源与上下文

- 来源项目：`{project_slug}`（条目 `{it['id']}`，阶段 `{it['stage']}`，发现渠道 `{it['detected_by']}`）
- 原始证据摘要：{it['evidence_detail']}
- 注：本卡片由 `scripts/harvest_lessons.py` 从项目 `log/pitfalls.yaml` 自动提炼生成，初始状态为 `draft` / `{ev}`，经人工核实并补充实测证据链接后可晋级。

## 预期与实际

- 现象：{it['symptom']}

## 根因与替代解释

{it['root_cause']}

## 修复与复测

{it['fix']}

## 可复用规则

- {it['invariant_statement']}{check_note}

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| {today} | `{project_slug}` | 首次发现 | 已修复并通过项目内门禁复测 | 初版沉淀 |
"""
        out_path.write_text(content, encoding="utf-8")
        created.append(out_path)
    return created


def main() -> int:
    parser = argparse.ArgumentParser(description="Harvest reusable engineering lessons from a project's log/pitfalls.yaml.")
    parser.add_argument("project_dir", help="Path to the project directory containing log/pitfalls.yaml")
    parser.add_argument("--ids", default="", help="Comma-separated PIT IDs to harvest (default: all repo_candidate entries)")
    parser.add_argument("--bundle", nargs="?", const="__DEFAULT__", default=None, help="Write GitHub contribution bundle Markdown (default: <project_dir>/releases/repo-contribution-bundle.md)")
    parser.add_argument("--write-lessons", action="store_true", help="Write draft LSN-XXXX cards into knowledge/lessons/")
    parser.add_argument("--lessons-dir", default="", help="Override output directory for --write-lessons (useful for testing)")
    parser.add_argument("--check", action="store_true", help="Run scripts/validate_repo.py after writing lessons")
    args = parser.parse_args()

    proj_dir = Path(args.project_dir).resolve()
    pitfalls_path = proj_dir / "log" / "pitfalls.yaml"
    if not pitfalls_path.exists():
        print(f"[HARVEST][ERROR] Missing pitfalls ledger: {pitfalls_path}", file=sys.stderr)
        print("  Tip: Copy templates/pitfalls.yaml to <project_dir>/log/pitfalls.yaml first.", file=sys.stderr)
        return 1

    meta, items = parse_pitfalls_yaml(pitfalls_path)
    slug = str(meta.get("project") or proj_dir.name)
    include_ids = {x.strip() for x in args.ids.split(",") if x.strip()} if args.ids else None
    candidates, project_only = filter_candidates(items, include_ids)

    print(f"[HARVEST] Project: {slug} | Total active: {len(candidates) + len(project_only)} "
          f"| repo_candidate: {len(candidates)} | project_only: {len(project_only)}")
    for it in candidates:
        chk = f" [{it['invariant_check']}]" if it["invariant_check"] else ""
        det = " *USER*" if it["detected_by"] == "user_review" else ""
        print(f"  + {it['id']:7s} [{it['target_asset']:8s}] (S{it['stage']}){det}{chk} {it['title']}")

    if not candidates:
        print("[HARVEST] No repo_candidate entries found. Nothing to export.")
        return 0

    if args.bundle is not None:
        out_bundle = (
            (proj_dir / "releases" / "repo-contribution-bundle.md")
            if args.bundle == "__DEFAULT__"
            else Path(args.bundle).resolve()
        )
        out_bundle.parent.mkdir(parents=True, exist_ok=True)
        out_bundle.write_text(
            render_bundle_markdown(slug, proj_dir, candidates, len(project_only)),
            encoding="utf-8",
        )
        print(f"[HARVEST] Wrote contribution bundle: {out_bundle}")

    if args.write_lessons:
        target_dir = Path(args.lessons_dir).resolve() if args.lessons_dir else LESSONS_DIR
        written = write_lesson_drafts(slug, candidates, target_dir)
        if written:
            for p in written:
                print(f"[HARVEST] Generated draft lesson card: {p}")
        else:
            print("[HARVEST] No candidates had target_asset == 'lesson'; skipped LSN card generation.")

    if args.check:
        res = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_repo.py")])
        return res.returncode

    return 0


if __name__ == "__main__":
    sys.exit(main())
