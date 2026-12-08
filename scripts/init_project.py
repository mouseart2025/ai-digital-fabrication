#!/usr/bin/env python3
"""One-click project scaffold generator for ai-digital-fabrication (PRD v0.2).

Creates a standardized Fab Academy + AI Digital Fabrication project directory
under `projects/<slug>/` with pre-populated PRD template, constraints.yaml,
and standard subdirectories.

Usage:
    python3 scripts/init_project.py 02-auto-waterer --title "桌面自动浇花器"
    python3 scripts/init_project.py _smoke-test --title "Smoke Test" --dry-run
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECTS_DIR = ROOT / "projects"
PRD_TEMPLATE = ROOT / "templates" / "project-prd-template.md"

SUBDIRS = [
    "design/exports",
    "electronics/pcb/gerbers",
    "firmware/src",
    "generators",
    "genomes",
    "guide",
    "log",
    "reproduction",
    "releases",
]


def make_default_constraints(slug: str, title: str) -> str:
    today = date.today().isoformat()
    return f"""# Single Source of Truth — Mechanical & PCB Constraints ({slug})
# Generated on {today} by scripts/init_project.py
# Always populate COTS dimensions from catalog/seeed-cots/*.yaml before coding!

project:
  slug: "{slug}"
  title: "{title}"
  version: "0.1.0"
  updated: "{today}"

board:
  name: "{slug.upper()}"
  revision: "REV 0.1"
  fab_target: "JLCPCB-2L-1.6mm-1oz"
  thickness_mm: 1.6
  copper_oz: 1.0
  gnd_plane_layer: "F.Cu+B.Cu"

dfm:
  edge_clearance_mm: 0.8
  courtyard_gap_mm: 0.8
  min_trace_width_mm: 0.20
  signal_trace_width_mm: 0.25
  power_3v3_width_mm: 0.50
  power_5v_width_mm: 1.20
  motor_trace_width_mm: 1.20
  min_via_drill_mm: 0.30
  min_via_pad_mm: 0.60
  chamfer_45_mm: 1.20

grounding:
  net: "GND"
  layers: ["F.Cu", "B.Cu"]
  clearance_mm: 0.30
  edge_clearance_mm: 0.50
  thermal_gap_mm: 0.35
  thermal_bridge_width_mm: 0.30
  remove_islands: true

fdm_tolerances:
  m3_clearance_hole_mm: 3.4
  m3_heatset_hole_mm: 4.0
  m2_clearance_hole_mm: 2.2
  sliding_fit_clearance_mm: 0.40
"""


def make_project_readme(slug: str, title: str) -> str:
    return f"""# {title}（`{slug}`）

本项目基于 `ai-digital-fabrication` 开源数字制造底座创建，遵循 Fab Academy 6 阶段硬门禁流程。

## 推进清单
- [ ] **Stage 0｜一页纸 PRD 签核**：完善 [prd.md](prd.md) 并确认目标与边界
- [ ] **Stage 1｜概念草图与系统框图**：在 `design/` 下保存概念图与结构/电路框图并拍板
- [ ] **Stage 2｜实测尺寸与约束锁定**：核对 `catalog/seeed-cots/` 并锁定 [electronics/pcb/constraints.yaml](electronics/pcb/constraints.yaml)
- [ ] **Stage 3｜代码化机电软同源生成**：在 `generators/` 编写 3D STL、PCB 与固件生成器
- [ ] **Stage 4｜真引擎硬门禁自检**：通过 STL 水密/防穿模校验与 KiCad 9 原生铺铜 0 错误 DRC
- [ ] **Stage 5｜交互驾驶舱与实物制造**：输出 `guide/index.html` 与 6 目录制造 ZIP 并记录实物照片
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize a new AI Digital Fabrication project scaffold.")
    parser.add_argument("slug", help="Lowercase kebab-case project folder name, e.g. 02-auto-waterer")
    parser.add_argument("--title", default="", help="Human-readable project title")
    parser.add_argument("--dry-run", action="store_true", help="Preview created files without writing to disk")
    args = parser.parse_args()

    slug = args.slug.strip().lower()
    if not re.match(r"^[a-z0-9][a-z0-9-]{1,48}$", slug):
        print(f"[ERROR] Invalid slug '{slug}'. Use lowercase kebab-case (e.g. 02-auto-waterer).", file=sys.stderr)
        return 1

    title = args.title.strip() or slug
    target = PROJECTS_DIR / slug
    if target.exists() and not args.dry_run:
        print(f"[ERROR] Project directory already exists: {target.relative_to(ROOT)}", file=sys.stderr)
        return 1

    if args.dry_run:
        print(f"[DRY-RUN] Would create project scaffold at {target.relative_to(ROOT)}/")
        for sd in SUBDIRS:
            print(f"  + {sd}/")
        print("  + prd.md (from templates/project-prd-template.md)")
        print("  + README.md")
        print("  + electronics/pcb/constraints.yaml")
        return 0

    for sd in SUBDIRS:
        (target / sd).mkdir(parents=True, exist_ok=True)

    if PRD_TEMPLATE.exists():
        prd_text = PRD_TEMPLATE.read_text(encoding="utf-8").replace(
            "`[例如：会害羞的桌面机械含羞草灯 / 桌面自动浇花器]`",
            f"`{title}`",
        )
        (target / "prd.md").write_text(prd_text, encoding="utf-8")
    else:
        shutil.copyfile(PRD_TEMPLATE, target / "prd.md")

    (target / "README.md").write_text(make_project_readme(slug, title), encoding="utf-8")
    (target / "electronics" / "pcb" / "constraints.yaml").write_text(
        make_default_constraints(slug, title), encoding="utf-8"
    )

    print(f"[INIT-PROJECT] Created standardized project scaffold: {target.relative_to(ROOT)}/")
    print(f"  Next step (Stage 0): Complete {target.relative_to(ROOT)}/prd.md and sign off before coding.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
