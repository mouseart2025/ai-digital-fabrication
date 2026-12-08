#!/usr/bin/env python3
"""Reusable Cockpit Link Auditor & 6-Folder Manufacturing ZIP Packager (ARCH v0.3)."""

from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any


def check_html_links(html_path: Path) -> dict[str, Any]:
    """Verify all relative `href`/`src` links in an HTML cockpit resolve to real files."""
    if not html_path.exists():
        return {"status": "FAIL", "error": f"Missing HTML file: {html_path}"}
    html = html_path.read_text(encoding="utf-8")
    broken: list[str] = []
    raw_md: list[str] = []
    total = 0
    for m in re.finditer(r'(?:href|src)="(\.\./[^"]+)"', html):
        rel = m.group(1)
        if "${" in rel:
            continue
        total += 1
        if rel.lower().endswith(".md"):
            raw_md.append(rel)
        tgt = (html_path.parent / rel).resolve()
        if not tgt.exists():
            broken.append(rel)
    return {
        "status": "PASS" if (not broken and not raw_md) else "FAIL",
        "checked_links": total,
        "broken_links": broken,
        "raw_md_links": raw_md,
    }


def build_6folder_zip(zip_path: Path, project_dir: Path, file_map: list[tuple[str, str]], readme_text: str) -> dict[str, Any]:
    """Package project deliverables into a clean 6-folder manufacturing ZIP."""
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    seen: set[str] = set()
    count = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("README.txt", readme_text.encode("utf-8"))
        count += 1
        for src_rel, dst_folder in file_map:
            src = project_dir / src_rel
            if not src.exists():
                raise FileNotFoundError(f"Missing delivery file: {src}")
            arcname = f"{dst_folder}/{src.name}"
            if arcname in seen:
                continue
            seen.add(arcname)
            zf.write(src, arcname=arcname)
            count += 1
    return {
        "status": "PASS",
        "zip": str(zip_path),
        "file_count": count,
        "size_kb": round(zip_path.stat().st_size / 1024.0, 1),
    }


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python3 tools/fab_gates/package_gate.py <guide/index.html>", file=sys.stderr)
        return 2
    res = check_html_links(Path(sys.argv[1]))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
