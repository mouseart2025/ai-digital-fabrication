#!/usr/bin/env python3
"""Multi-Track Project Scaffold Generator for ai-digital-fabrication (v0.19.0+).

Creates a standardized Fab Academy + AI Digital Fabrication project directory
with track-specific starter specs (`fdm`, `laser`, `hybrid`, `uav`), pre-populated
PRD template, `constraints.yaml`, single-source `electronics-manifest.json`
(`fab-electronics/v1`), starter `bom.csv`, Stage 0 `guide/cockpit-manifest.json`,
and standard subdirectories.

Usage:
    python3 scripts/init_project.py 08-auto-waterer --title "桌面自动浇花器" --track fdm
    python3 scripts/init_project.py 09-laser-lamp --title "激光切割光影灯" --track laser
    python3 scripts/init_project.py 10-star-light --title "星云夜灯" --track hybrid
    python3 scripts/init_project.py 11-micro-quad --title "微型四旋翼" --track uav
    python3 scripts/init_project.py _smoke-test --title "Smoke Test" --track fdm --dry-run
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PROJECTS_DIR = ROOT / "projects"
PRD_TEMPLATE = ROOT / "templates" / "project-prd-template.md"
PITFALLS_TEMPLATE = ROOT / "templates" / "pitfalls.yaml"

ALLOWED_TRACKS = ("fdm", "laser", "hybrid", "uav")

BASE_SUBDIRS = [
    "design/exports",
    "electronics/pcb/gerbers",
    "schematic",
    "firmware/src",
    "generators",
    "genomes",
    "guide",
    "log",
    "reproduction",
    "releases",
]

TRACK_META: dict[str, dict[str, Any]] = {
    "fdm": {
        "label": "FDM 3D 打印 + 机电一体化",
        "extra_subdirs": [],
        "equipment": ["FDM 3D 打印机 (0.4 mm 喷嘴)", "2 层 PCB 打样"],
        "gate_hint": "python3 tools/fab_gates/fab_check.py <project_dir>",
    },
    "laser": {
        "label": "激光切割板材结构（Track C / 华夫格 / 榫卯）",
        "extra_subdirs": ["design/laser"],
        "equipment": ["CO2 / 二极管激光切割机 (3 mm 椴木胶合板 / 亚克力)"],
        "gate_hint": "python3 tools/fab_gates/laser_gate.py <project_dir>/design/laser/ && python3 tools/fab_gates/fab_check.py <project_dir>",
    },
    "hybrid": {
        "label": "AI 有机外衣 + 参数化 COTS 内胆混合制造",
        "extra_subdirs": ["design/laser", "design/organic"],
        "equipment": ["FDM 3D 打印机", "激光切割机 / 有机外衣混合工艺", "2 层 PCB 打样"],
        "gate_hint": "python3 tools/fab_gates/dfm_gate.py <project_dir>/design/exports/ && python3 tools/fab_gates/fab_check.py <project_dir>",
    },
    "uav": {
        "label": "微型多旋翼无人机（Micro-UAV Domain Pack）",
        "extra_subdirs": ["design/uav"],
        "equipment": ["FDM 3D 打印机 (PETG / PLA-CF)", "微型多旋翼动力与飞控套件"],
        "gate_hint": "python3 tools/fab_gates/uav_gate.py <project_dir>/design/uav/uav-spec.json && python3 tools/fab_gates/fab_check.py <project_dir>",
    },
}


def make_default_constraints(slug: str, title: str, track: str) -> str:
    today = date.today().isoformat()
    return f"""# Single Source of Truth — Mechanical, Form & PCB Constraints ({slug})
# Generated on {today} by scripts/init_project.py (track={track})
# Always populate COTS dimensions from catalog/seeed-cots/*.yaml before coding!

project:
  slug: "{slug}"
  title: "{title}"
  track: "{track}"
  version: "0.1.0"
  updated: "{today}"

# Stage 1B Form Proportion Budget (populate from `ortho_measure.py analyze design/concept-ortho-3view.png`)
form_proportions:
  source_ortho_sheet: "design/concept-ortho-3view.png"
  target_outer_diameter_mm: 80.0
  target_hd_ratio: 0.45
  hd_tolerance: 0.06
  bottom_taper_ratio: 0.90
  top_slope_deg: 0.0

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


def make_starter_electronics_manifest(slug: str, title: str) -> dict[str, Any]:
    return {
        "schema": "fab-electronics/v1",
        "name": slug.replace("-", "_"),
        "title": f"{title} Carrier Board",
        "rev": "0.1",
        "date": date.today().isoformat(),
        "board": {"shape": "rect", "width_mm": 50.0, "height_mm": 40.0, "cx": 100.0, "cy": 100.0},
        "rules": {"trace_width_mm": 0.30, "clearance_mm": 0.25, "power_width_mm": 0.50, "gnd_pour": True},
        "components": [
            {
                "ref": "J1",
                "type": "HDR_1x3",
                "value": "IO_HDR",
                "pins": [
                    {"num": "1", "name": "3V3", "net": "3V3"},
                    {"num": "2", "name": "SIG", "net": "SIG_1"},
                    {"num": "3", "name": "GND", "net": "GND"},
                ],
                "pcb": {"x": 86.0, "y": 100.0, "rot": 0},
                "sch": {"col": 0},
            },
            {
                "ref": "R1",
                "type": "R_0805",
                "value": "10k",
                "lcsc": "C17414",
                "pins": [
                    {"num": "1", "name": "A", "net": "SIG_1"},
                    {"num": "2", "name": "B", "net": "3V3"},
                ],
                "pcb": {"x": 108.0, "y": 100.0, "rot": 0},
            },
            {
                "ref": "H1",
                "type": "MOUNT_M3",
                "value": "M3",
                "pins": [],
                "pcb": {"x": 79.0, "y": 84.0},
            },
        ],
    }


def make_track_spec(slug: str, title: str, track: str) -> tuple[str, dict[str, Any]]:
    if track == "laser":
        return "design/laser/laser-spec.json", {
            "schema": "fab-laser/v1",
            "project": slug,
            "title": title,
            "material": "basswood_plywood_3mm",
            "thickness_mm": 3.0,
            "kerf_mm": 0.15,
            "sheet_size_mm": [400.0, 300.0],
            "joint_type": "finger_joint",
            "min_feature_width_mm": 3.0,
        }
    if track == "hybrid":
        return "design/organic/hybrid-shell-spec.json", {
            "schema": "fab-hybrid-shell/v1",
            "project": slug,
            "title": title,
            "outer_shell": {
                "target_height_mm": 120.0,
                "wall_thickness_mm": 2.4,
                "socket_type": "conical_no_support",
                "adapter_fallback": "tools/fab_cad/organic_shell.py",
            },
            "inner_chassis": {
                "mcu_cots_ref": "catalog/seeed-cots/xiao-esp32c6.yaml",
                "fastener": "M3x8 + M3 heat-set insert",
            },
        }
    if track == "uav":
        return "design/uav/uav-spec.json", {
            "schema": "fab-uav/v1",
            "project": slug,
            "title": title,
            "frame_class": "micro_quad_85mm",
            "motor_count": 4,
            "prop_diameter_in": 2.0,
            "auw_target_g": 85.0,
            "min_thrust_to_weight": 2.5,
            "frame_material": "PETG",
            "arm_thickness_mm": 3.0,
            "battery_cells_s": 2,
        }
    return "design/mech-spec.json", {
        "schema": "fab-kinematics/v1",
        "project": slug,
        "units": {"length": "mm", "angle": "deg"},
        "joints": [],
        "couplings": [],
        "static_parts": [],
        "ignore_pairs": [],
    }


def make_starter_bom_csv(track: str) -> str:
    header = "item,qty,unit,category,catalog_ref,notes\n"
    if track == "laser":
        return (
            header
            + "3mm Basswood Plywood Sheet 400x300mm,1,sheet,structural,catalog/laser-enclosure/plywood-basswood-3mm.yaml,Primary laser-cut enclosure panels\n"
            + "M3x10 Pan Head Screw + Nut,4,set,fastener,,Removable service panel fasteners\n"
        )
    if track == "uav":
        return (
            header
            + "Brushless Motor 1103 8000KV,4,pcs,actuation,catalog/micro-uav/,Micro-UAV propulsion set\n"
            + "2S 450mAh LiPo Battery (XT30),1,pcs,power,catalog/micro-uav/,Main flight battery\n"
            + "PETG Frame Print (~28g),1,pcs,structural,,0.4mm nozzle 4 walls\n"
        )
    if track == "hybrid":
        return (
            header
            + "Seeed Studio XIAO ESP32-C6,1,pcs,controller,catalog/seeed-cots/xiao-esp32c6.yaml,Core MCU in parametric inner chassis\n"
            + "PLA Matte Organic Outer Shell (~65g),1,pcs,structural,,Printed via organic_shell.py\n"
            + "M3x8 Screw + Heat-Set Insert,4,set,fastener,,Tool-free shell-to-chassis lock\n"
        )
    return (
        header
        + "Seeed Studio XIAO ESP32-C6,1,pcs,controller,catalog/seeed-cots/xiao-esp32c6.yaml,Main controller\n"
        + "10k 0805 Resistor (R1),1,pcs,electronics,,LCSC C17414\n"
        + "M3x8 Screw + Heat-Set Insert,4,set,fastener,,Serviceable enclosure fasteners\n"
    )


def make_stage0_manifest(slug: str, title: str, track: str) -> dict[str, Any]:
    tmeta = TRACK_META[track]
    manifest: dict[str, Any] = {
        "title": title,
        "subtitle": f"Stage 0 需求基线骨架 · {tmeta['label']}",
        "case_id": slug,
        "version": "v0.1",
        "stage": 0,
        "track": track,
        "language": "zh-CN",
        "badges": [
            {"label": "Stage 0 需求对齐中", "tone": "warn"},
            {"label": f"Track: {track.upper()}", "tone": "info"},
        ],
        "prd_summary": {
            "goal": "待补充：一句话产品目标与核心体验",
            "states": ["IDLE 待机", "ACTIVE 运行", "ALERT 提示"],
            "in_scope": ["待补充：本期核心交互与硬件功能"],
            "out_of_scope": ["待补充：本期排除的过度设计边界"],
        },
        "concept_options": [],
        "maker_summary": {
            "audience": "创客空间工作坊 / 桌面原型",
            "equipment": list(tmeta["equipment"]),
            "power": "USB-C 5V" if track != "uav" else "2S LiPo (XT30)",
            "serviceability": "免胶水可拆装配",
        },
        "parts": [],
        "hardware_items": [],
        "assembly_steps": [],
        "context_volumes": [],
        "pcb": {},
        "pins": [],
        "checklist": [
            {"gate": "G1", "item": "首件制造公差、外壳锁紧与安装孔穿销核验"},
            {"gate": "G2", "item": "单源电子清单 SCH-PCB-01 对账 & KiCad ERC/DRC 0 错"},
            {"gate": "G3", "item": "限流通电与待机功耗/温升核验"},
            {"gate": "G4", "item": "全状态机交互触发与异常恢复测试"},
            {"gate": "G5", "item": "整机免胶水装配与连续烤机验收"},
        ],
        "downloads": [
            {"label": "一页纸 PRD", "href": "../prd.md", "kind": "doc"},
            {"label": "BOM 清单", "href": "../bom.csv", "kind": "csv"},
        ],
    }
    if track == "laser":
        manifest["process_mode"] = "laser"
    return manifest


def make_project_readme(slug: str, title: str, track: str) -> str:
    tmeta = TRACK_META[track]
    return f"""# {title}（`{slug}`｜Track: `{track}`）

本项目基于 `ai-digital-fabrication` 开源数字制造底座创建（工艺轨道：**{tmeta['label']}**），遵循 Fab Academy 6 阶段渐进式活文档与真引擎硬门禁流程。

## 推进清单
- [ ] **Stage 0｜需求 PRD & 骨架驾驶舱**：完善 [prd.md](prd.md)，编译 Stage 0 `guide/index.html` 并人工签核
- [ ] **Stage 1｜外观比选 & 正交三视图标定**：在 `concept_options` 比选方案 → 用 `templates/ortho-3view-prompt-template.md` 生成正交三视图 → 用 `tools/fab_cad/ortho_measure.py analyze` 锁定 `form_proportions`
- [ ] **Stage 2｜实测尺寸与约束锁定**：核对 `catalog/seeed-cots/`（115 张器件卡）与 `catalog/models/manifest.json`（85 款标准件 3D 实模）并锁定 [electronics/pcb/constraints.yaml](electronics/pcb/constraints.yaml)
- [ ] **Stage 3｜分段机电软同源生成**：3A 参数化 CAD/激光/有机外衣 → 3B 单源电子清单 [electronics/electronics-manifest.json](electronics/electronics-manifest.json)（`tools/fab_pcb/compile_electronics.py`）→ 3C 同源接线图、固件与 [bom.csv](bom.csv)
- [ ] **Stage 4｜真引擎硬门禁自检**：执行 `{tmeta['gate_hint']}`
- [ ] **Stage 5｜交互驾驶舱与实物制造**：重新编译 `guide/index.html` 与 6 目录制造 ZIP 并记录实物首件照片
"""


def init_project(
    slug: str,
    title: str = "",
    track: str = "fdm",
    output_dir: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    slug_norm = slug.strip().lower()
    if not re.match(r"^[a-z0-9][a-z0-9-]{1,48}$", slug_norm):
        raise ValueError(f"Invalid slug '{slug_norm}'. Use lowercase kebab-case (e.g. 08-auto-waterer).")
    if track not in ALLOWED_TRACKS:
        raise ValueError(f"Unsupported track '{track}'. Allowed: {list(ALLOWED_TRACKS)}")

    title_str = title.strip() or slug_norm
    target = (output_dir.resolve() if output_dir else (PROJECTS_DIR / slug_norm))
    if target.exists() and not dry_run:
        raise FileExistsError(f"Project directory already exists: {target}")

    tmeta = TRACK_META[track]
    subdirs = list(BASE_SUBDIRS) + list(tmeta["extra_subdirs"])
    spec_rel, spec_payload = make_track_spec(slug_norm, title_str, track)

    planned_files = [
        "prd.md",
        "README.md",
        "bom.csv",
        "electronics/pcb/constraints.yaml",
        "electronics/electronics-manifest.json",
        "guide/cockpit-manifest.json",
        "log/pitfalls.yaml",
        spec_rel,
    ]
    if dry_run:
        return {"status": "DRY_RUN", "track": track, "target": str(target), "subdirs": subdirs, "files": planned_files}

    for sd in subdirs:
        (target / sd).mkdir(parents=True, exist_ok=True)

    if PRD_TEMPLATE.exists():
        prd_text = PRD_TEMPLATE.read_text(encoding="utf-8").replace(
            "`[例如：会害羞的桌面机械含羞草灯 / 桌面自动浇花器]`",
            f"`{title_str}`",
        )
        (target / "prd.md").write_text(prd_text, encoding="utf-8")
    else:
        (target / "prd.md").write_text(f"# {title_str} PRD\n", encoding="utf-8")

    (target / "README.md").write_text(make_project_readme(slug_norm, title_str, track), encoding="utf-8")
    (target / "bom.csv").write_text(make_starter_bom_csv(track), encoding="utf-8")
    (target / "electronics" / "pcb" / "constraints.yaml").write_text(
        make_default_constraints(slug_norm, title_str, track), encoding="utf-8"
    )
    (target / "electronics" / "electronics-manifest.json").write_text(
        json.dumps(make_starter_electronics_manifest(slug_norm, title_str), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (target / "guide" / "cockpit-manifest.json").write_text(
        json.dumps(make_stage0_manifest(slug_norm, title_str, track), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    spec_path = target / spec_rel
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(json.dumps(spec_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if PITFALLS_TEMPLATE.exists():
        pit_txt = (
            PITFALLS_TEMPLATE.read_text(encoding="utf-8")
            .replace("__PROJECT_SLUG__", slug_norm)
            .replace("__DATE__", date.today().isoformat())
        )
        (target / "log" / "pitfalls.yaml").write_text(pit_txt, encoding="utf-8")

    return {"status": "CREATED", "track": track, "target": str(target), "subdirs": subdirs, "files": planned_files}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Initialize a multi-track AI Digital Fabrication project scaffold.")
    parser.add_argument("slug", help="Lowercase kebab-case project folder name, e.g. 08-auto-waterer")
    parser.add_argument("--title", default="", help="Human-readable project title")
    parser.add_argument("--track", choices=ALLOWED_TRACKS, default="fdm", help="Fabrication track (fdm|laser|hybrid|uav)")
    parser.add_argument("--output-dir", default=None, help="Optional custom target directory (defaults to projects/<slug>)")
    parser.add_argument("--dry-run", action="store_true", help="Preview created files without writing to disk")
    args = parser.parse_args(argv)

    try:
        res = init_project(
            slug=args.slug,
            title=args.title,
            track=args.track,
            output_dir=Path(args.output_dir) if args.output_dir else None,
            dry_run=args.dry_run,
        )
    except (ValueError, FileExistsError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    if args.dry_run:
        print(f"[DRY-RUN] Would create track={res['track']} project scaffold at {res['target']}/")
        for sd in res["subdirs"]:
            print(f"  + {sd}/")
        for f in res["files"]:
            print(f"  + {f}")
        return 0

    print(f"[INIT-PROJECT] Created track={res['track']} project scaffold: {res['target']}/")
    print(f"  Next step (Stage 0): Complete {res['target']}/prd.md, then compile the Stage 0 cockpit:")
    print(f"  python3 tools/fab_cockpit/build_cockpit.py {res['target']}/guide/cockpit-manifest.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
