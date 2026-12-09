---
id: LSN-0020
title: 混合工艺箱体参考壳、零方孔 CAD 原语库与声明式避障接线图管线
type: lesson
source_experiments: []
source_projects: [evals/fab-academy-shadow/runs/pilot-02-distance-clock, evals/fab-academy-shadow/runs/pilot-03-smart-bin, evals/fab-academy-shadow/runs/pilot-03-smart-bin-flash]
skills: [FA-01, FA-05, FA-11, FA-14]
applies_to_process: [mechanical-design, laser-cutting, 3d-printing, pcb-design, system-integration]
applies_to_hardware: [xiao-esp32s3, grove-servo-es08a, grove-vl53l0x, max98357a-i2s-amp, speaker-40mm-8ohm-2w]
applies_to_tools: [python3, kicad9, webgl]
lifecycle: draft
evidence: E2
created: 2026-12-09
last_reused: 2026-12-09
supersedes: []
---

# LSN-0020｜混合工艺箱体参考壳、零方孔 CAD 原语库与声明式避障接线图管线

## 一句话经验

**激光切割 + 3D 打印混合工艺项目必须在 `cockpit-manifest.json` 中显式声明 `context_volumes` 整机参考壳，避免 3D 视口呈现“悬空零件”；3D 打印件的圆孔/沉台/热熔螺母柱须使用真实圆弧流形原语（`tools/fab_cad/primitives.py` 或 `manifold3d`/`build123d`），严禁方孔拼凑；电子接线图推荐由声明式编译器 `tools/fab_wiring/render_wiring.py` 生成，彻底消除手工 SVG 导线横穿主控框的视觉硬伤。**

## 来源与上下文

- 实战来源：Wave 2 影子评测（`pilot-03-smart-bin` 与 `pilot-03-smart-bin-flash`）及 Wave 1/2 四项目横向视觉复核：
  1. **混合工艺 3D 视口悬浮问题**：当项目主体为 3 mm 桦木激光箱体 + 130×90 mm PCB 时，仅加载 8 个 3D 打印支架 STL 会导致零件在 3D 视口里漂浮在半空，看不出整机落位；加入 WebGL 1.0 硬件深度缓冲与带 12 棱线框的 `context_volumes` 后，整机装配关系一目了然。
  2. **轻量模型方孔像素块妥协**：`DSv4.1 Flash` 为规避手写 CSG 开放边，将所有圆孔退化为正交矩形网格方孔，导致喇叭压环与前凸台观感粗糙。通过提供零依赖真圆弧流形原语库 `tools/fab_cad/primitives.py`，无需外部依赖即可稳定生成 `open_edges == 0` 的真圆孔/热熔螺母柱。
  3. **手工 SVG 接线图穿框问题**：`pilot-03-smart-bin` 的手工 `wiring.svg` 中两条绿色 I²C 线直接横穿 `U1 XIAO ESP32S3` 方框并压住引脚文字。通过 `tools/fab_wiring/render_wiring.py` 强制三列布局 + 外部独立走线走廊，可根治导线穿框与标注压字。
  4. **公差与基础件缺口**：多个项目重复估算热熔螺母孔径、激光 kerf、喇叭与霍尔封装尺寸，现已统一收敛至 `catalog/tolerances.yaml` 与 `catalog/seeed-cots/`。

## 三条可执行工程规范

1. **统一查表取公差**：所有 FDM 过孔/热熔螺母孔、钢轴配合间隙、3 mm 桦木/亚克力激光切缝与 24 GHz 毫米波透波壁厚，统一从 [catalog/tolerances.yaml](../../catalog/tolerances.yaml) 读取。
2. **真圆弧流形原语优先**：无 `manifold3d`/`build123d` 环境时，直接复用 `tools/fab_cad/primitives.py`（`make_cylinder`, `make_tube`, `make_heatset_boss`, `make_square_flange_with_round_hole`），所有原语均保证 `open_edges == 0`。
3. **接线图与参考壳声明化**：`wiring.svg` 优先调用 `tools/fab_wiring/render_wiring.py` 生成；激光板件与 PCB 同步写入 `guide/cockpit-manifest.json` 的 `context_volumes`。

## 适用与不适用条件

- 适用：所有采用 FDM 3D 打印、激光切割混合箱体及 2 层 PCB 的科创硬件项目。
- 不适用：纯自由曲面工业造型雕塑（需 Blender / Rhino / build123d Loft）。

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-09 | Wave 2 `pilot-03-smart-bin-flash` 参考壳预览与四项目横向复核 | 混合木箱 + 3D 打印支架 + 2 层 PCB | 落地 `tolerances.yaml`、`primitives.py`、`render_wiring.py` 与 2 张通用件卡 | 首次归档 |
