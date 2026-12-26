#!/usr/bin/env python3
"""Harvest and deduplicate `catalog-gaps.yaml` files across workspaces into a prioritized backlog.

PRD v0.5 Gate D (`catalog-gaps.yaml` feedback loop into `seeed-ai-ready-assets` expansion pool).

Usage:
    python3 scripts/harvest_catalog_gaps.py --scan-dir projects --scan-dir evals --json
    python3 scripts/harvest_catalog_gaps.py --scan-dir projects --out catalog/catalog-gaps-backlog.yaml
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]


def _normalize_need(raw: str) -> str:
    return " ".join(str(raw or "").strip().lower().split())


def harvest_gaps(scan_dirs: list[Path]) -> dict[str, Any]:
    """Scan directories for `catalog-gaps.yaml`, deduplicate by normalized need, and rank by frequency."""
    files_scanned: list[str] = []
    agg: dict[str, dict[str, Any]] = {}

    for root in scan_dirs:
        if not root.exists():
            continue
        candidates = [root] if root.is_file() else sorted(root.rglob("catalog-gaps.yaml"))
        for fp in candidates:
            if not fp.is_file():
                continue
            try:
                doc = yaml.safe_load(fp.read_text(encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(doc, dict):
                continue
            gaps = doc.get("gaps")
            if not isinstance(gaps, list):
                continue
            try:
                rel_src = str(fp.resolve().relative_to(REPO_ROOT.resolve()))
            except ValueError:
                rel_src = str(fp.resolve())
            files_scanned.append(rel_src)

            for g in gaps:
                if not isinstance(g, dict):
                    continue
                need_raw = str(g.get("need") or "").strip()
                norm = _normalize_need(need_raw)
                if not norm:
                    continue
                date_str = str(g.get("date") or dt.date.today().isoformat()).strip()
                reason = str(g.get("reason") or "").strip()
                ctx = str(g.get("context") or "").strip()

                entry = agg.get(norm)
                if entry is None:
                    entry = {
                        "need": need_raw,
                        "normalized_need": norm,
                        "occurrences": 0,
                        "first_seen": date_str,
                        "last_seen": date_str,
                        "reasons": [],
                        "contexts": [],
                        "sources": [],
                        "status": "OPEN",
                    }
                    agg[norm] = entry

                entry["occurrences"] += 1
                if date_str and date_str < entry["first_seen"]:
                    entry["first_seen"] = date_str
                if date_str and date_str > entry["last_seen"]:
                    entry["last_seen"] = date_str
                if reason and reason not in entry["reasons"]:
                    entry["reasons"].append(reason)
                if ctx and ctx not in entry["contexts"]:
                    entry["contexts"].append(ctx)
                if rel_src not in entry["sources"]:
                    entry["sources"].append(rel_src)

    ranked = sorted(
        agg.values(),
        key=lambda x: (-int(x["occurrences"]), x["normalized_need"]),
    )
    return {
        "schema": "fab-catalog-gaps-backlog/v1",
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "files_scanned": len(files_scanned),
        "unique_gaps": len(ranked),
        "total_occurrences": sum(int(x["occurrences"]) for x in ranked),
        "backlog": ranked,
    }


def _render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Catalog Gaps Backlog (PRD v0.5 Gate D)",
        "",
        f"- Files scanned: **{report['files_scanned']}**",
        f"- Unique OUT_OF_CATALOG needs: **{report['unique_gaps']}** (total occurrences: **{report['total_occurrences']}**)",
        "",
    ]
    if not report["backlog"]:
        lines.append("_No open catalog gaps recorded._")
        return "\n".join(lines) + "\n"
    lines.append("| Rank | Need | Occurrences | First Seen | Last Seen | Reason | Sources |")
    lines.append("| :---: | :--- | :---: | :---: | :---: | :--- | :--- |")
    for idx, item in enumerate(report["backlog"], 1):
        reason = "; ".join(item["reasons"][:2]) or "—"
        srcs = ", ".join(item["sources"][:3])
        lines.append(
            f"| {idx} | `{item['need']}` | {item['occurrences']} | {item['first_seen']} | {item['last_seen']} | {reason} | `{srcs}` |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Harvest & deduplicate catalog-gaps.yaml across workspaces")
    parser.add_argument(
        "--scan-dir",
        action="append",
        dest="scan_dirs",
        help="Directory or catalog-gaps.yaml file to scan (repeatable; defaults to projects/, evals/, experiments/)",
    )
    parser.add_argument("--out", default=None, help="Optional output YAML backlog path (e.g. catalog/catalog-gaps-backlog.yaml)")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON to stdout")
    parser.add_argument("--markdown", action="store_true", help="Print Markdown table summary to stdout")
    args = parser.parse_args(argv)

    if args.scan_dirs:
        dirs = [Path(d) for d in args.scan_dirs]
    else:
        dirs = [REPO_ROOT / "projects", REPO_ROOT / "evals", REPO_ROOT / "experiments"]

    report = harvest_gaps(dirs)
    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(yaml.safe_dump(report, allow_unicode=True, sort_keys=False), encoding="utf-8")

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif args.markdown:
        print(_render_markdown(report))
    else:
        print(
            f"Harvested {report['unique_gaps']} unique gap(s) "
            f"({report['total_occurrences']} occurrence(s)) from {report['files_scanned']} file(s)."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
