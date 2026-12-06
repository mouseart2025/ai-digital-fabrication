#!/usr/bin/env python3
"""Build Categorized One-Click Manufacturing Delivery ZIP Packages (v0.9.7).

Packages all verified STLs, Laser SVGs, KiCad 9.0.6 0-error Gerbers/PCBs,
1:1 BOM CSVs, Firmware, and Manufacturing Guides into clean 6-folder ZIP archives
under `projects/01-fab-genome/releases/`.
"""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
RELEASES_DIR = PROJECT_DIR / "releases"
VERSION = "v0.9.11"

COMMON_STLS = [
    "design/exports/mimosa-base-shell.stl",
    "design/exports/mimosa-base-upper.stl",
    "design/exports/mimosa-pushrod-hub.stl",
    "design/exports/mimosa-hinge-collar.stl",
    "design/exports/mimosa-hinge-collar-6x.stl",
    "design/exports/birch-gear-sector-hub.stl",
    "design/exports/origami-lotus-02-petal.stl",
]

ROUTE_B_STLS = [
    "design/exports/mimosa-mid-deck.stl",
    "design/exports/mimosa-motor-clamp.stl",
    "design/exports/mimosa-drive-pinion.stl",
]

ROUTE_A_STLS = [
    "design/exports/mimosa-mid-deck-servo.stl",
    "design/exports/mimosa-drive-pinion-servo.stl",
]

COMMON_LASER = [
    "design/birch-mimosa-01-laser.svg",
]

ROUTE_B_PCB = [
    "electronics/pcb/gerbers/mimosa-base-gerbers.zip",
    "electronics/pcb/mimosa-base.kicad_pcb",
    "electronics/pcb/mimosa-base.kicad_dru",
    "electronics/pcb/mimosa-base-schematic.svg",
    "electronics/pcb/mimosa-base-routing.svg",
    "electronics/pcb/mimosa-base-render.svg",
    "electronics/pcb/constraints.yaml",
]

ROUTE_A_PCB = [
    "electronics/pcb/gerbers/mimosa-base-servo-gerbers.zip",
    "electronics/pcb/mimosa-base-servo.kicad_pcb",
    "electronics/pcb/mimosa-base-servo.kicad_dru",
    "electronics/pcb/mimosa-base-servo-schematic.svg",
    "electronics/pcb/mimosa-base-servo-routing.svg",
    "electronics/pcb/mimosa-base-servo-render.svg",
    "electronics/pcb/constraints.yaml",
]

FIRMWARE_FILES = [
    "firmware/platformio.ini",
    "firmware/src/main.cpp",
    "firmware/src/mimosa_fsm.h",
]

MANUAL_FILES = [
    "reproduction/manufacturing-guide.md",
    "genomes/genome-01-birch-mimosa.json",
    "genomes/genome-02-origami-lotus.json",
    "genomes/platform-v0.1.json",
]


def _make_readme(route_label: str, gerber_zip: str, bom_csv: str, env_hint: str) -> str:
    return f"""# 机械含羞草（Mechanical Mimosa）{VERSION} — {route_label} 制造交付包

## 目录结构（按制造环节分门别类）
- `01-3D-Print-STLs/`       全部水密 3D 打印 STL（已过 Gate S1-S7：0 开放边 / 0 碰撞 / 100% 耳叉支撑 / 官方硬件实测腔体）
- `02-Laser-SVG/`           方案 A 3mm 桦木宣纸叶 1:1 激光切割图（含试片梳）；方案 B 莲瓣与方案 A 共用 `birch-gear-sector-hub.stl` + M2 夹槽
- `03-PCB-Gerber-and-KiCad/` KiCad 9.0.6 原生铺铜 + 0 错误 DRC 验证的 Gerber ZIP（直接上传板厂）与源文件
- `04-BOM-and-Hardware/`    1:1 对齐的电子与五金采购清单 CSV（2.00mm JST-PH / HY2.0 统一针距）
- `05-Firmware/`            PlatformIO 真 VL53L0X + 双动力路线固件源码
- `06-Manuals-and-Params/`  6 阶段实物制造与 19 项拍照记录指导说明书 + 基因参数 JSON

## 快速开工 4 步
1. **PCB 打样**：直接将 `03-PCB-Gerber-and-KiCad/{gerber_zip}` 上传至嘉立创（2 层、1.6 mm、1 oz、沉金/喷锡均可）。
2. **物料采购**：按 `04-BOM-and-Hardware/{bom_csv}` 备齐电子件、2.00 mm 接插件、8×M3 热熔螺母、M3/M2 螺栓、Ø2×14 mm 钢销与 2 mm 茶色亚克力视窗（38×15 mm）。
3. **3D 打印**：齿轮/齿条/齿轮座请用 **PETG 平躺 XY 打印**（0.12–0.16 mm）；上罩平底 0 支撑。
4. **固件烧录**：在 `05-Firmware/` 下运行 `pio run -e {env_hint} -t upload` 并按 `06-Manuals-and-Params/manufacturing-guide.md` 完成 5.0V/150mA 限流首测与拍照归档。
"""


def build_zip(zip_name: str, file_map: list[tuple[str, str]], readme_text: str) -> tuple[Path, int, int]:
    RELEASES_DIR.mkdir(parents=True, exist_ok=True)
    out = RELEASES_DIR / zip_name
    count = 0
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("README.txt", readme_text.encode("utf-8"))
        count += 1
        seen: set[str] = set()
        for src_rel, dst_folder in file_map:
            src = PROJECT_DIR / src_rel
            if not src.exists():
                raise FileNotFoundError(f"Missing delivery file: {src}")
            arcname = f"{dst_folder}/{src.name}"
            if arcname in seen:
                continue
            seen.add(arcname)
            zf.write(src, arcname=arcname)
            count += 1
    return out, count, out.stat().st_size


def main() -> int:
    # 1. Route B Complete Package
    files_b = (
        [(p, "01-3D-Print-STLs") for p in COMMON_STLS + ROUTE_B_STLS]
        + [(p, "02-Laser-SVG") for p in COMMON_LASER]
        + [(p, "03-PCB-Gerber-and-KiCad") for p in ROUTE_B_PCB]
        + [("electronics/pcb/bom.csv", "04-BOM-and-Hardware")]
        + [(p, "05-Firmware") for p in FIRMWARE_FILES]
        + [(p, "06-Manuals-and-Params") for p in MANUAL_FILES]
    )
    out_b, cnt_b, sz_b = build_zip(
        f"mimosa-{VERSION}-route-b-complete.zip",
        files_b,
        _make_readme("路线 B（1218-N20 蜗轮自锁 + DRV8833）", "mimosa-base-gerbers.zip", "bom.csv", "mimosa_n20_birch"),
    )

    # 2. Route A Complete Package
    files_a = (
        [(p, "01-3D-Print-STLs") for p in COMMON_STLS + ROUTE_A_STLS]
        + [(p, "02-Laser-SVG") for p in COMMON_LASER]
        + [(p, "03-PCB-Gerber-and-KiCad") for p in ROUTE_A_PCB]
        + [("electronics/pcb/bom-route-a.csv", "04-BOM-and-Hardware")]
        + [(p, "05-Firmware") for p in FIRMWARE_FILES]
        + [(p, "06-Manuals-and-Params") for p in MANUAL_FILES]
    )
    out_a, cnt_a, sz_a = build_zip(
        f"mimosa-{VERSION}-route-a-complete.zip",
        files_a,
        _make_readme("路线 A（Seeed Grove-Servo 极简版）", "mimosa-base-servo-gerbers.zip", "bom-route-a.csv", "mimosa_servo_birch"),
    )

    # 3. All-in-One Dual-Route Archive
    files_all = (
        [(p, "01-3D-Print-STLs") for p in COMMON_STLS + ROUTE_B_STLS + ROUTE_A_STLS]
        + [(p, "02-Laser-SVG") for p in COMMON_LASER]
        + [(p, "03-PCB-Gerber-and-KiCad") for p in ROUTE_B_PCB + ROUTE_A_PCB]
        + [("electronics/pcb/bom.csv", "04-BOM-and-Hardware"), ("electronics/pcb/bom-route-a.csv", "04-BOM-and-Hardware")]
        + [(p, "05-Firmware") for p in FIRMWARE_FILES]
        + [(p, "06-Manuals-and-Params") for p in MANUAL_FILES]
    )
    out_all, cnt_all, sz_all = build_zip(
        f"mimosa-{VERSION}-all-files.zip",
        files_all,
        _make_readme("双路线完整合集（路线 B + 路线 A + 方案 A/B）", "mimosa-base(-servo)-gerbers.zip", "bom.csv / bom-route-a.csv", "mimosa_n20_birch"),
    )

    for p, cnt, sz in ((out_b, cnt_b, sz_b), (out_a, cnt_a, sz_a), (out_all, cnt_all, sz_all)):
        print(f"[DELIVERY-ZIP] {p.relative_to(PROJECT_DIR)} | {cnt} files | {sz / 1024:.1f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
