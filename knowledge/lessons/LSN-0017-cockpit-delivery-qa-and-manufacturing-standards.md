---
id: LSN-0017
title: 交付文档与驾驶舱质量标准（CQS-1~6）及真引擎闭环发布清单
type: lesson
source_experiments: []
source_projects: [projects/01-fab-genome]
skills: [AI-00, FA-05, FA-11, FA-14]
applies_to_process: [documentation, quality-assurance, electronics-production, 3d-printing]
applies_to_hardware: [xiao-esp32s3, drv8833, 1218-n20, grove-servo, vl53l0x]
applies_to_tools: [python3, kicad, platformio, mkdocs]
lifecycle: draft
evidence: E2
created: 2026-12-06
last_reused: 2026-12-06
supersedes: []
---

# LSN-0017｜交付文档与驾驶舱质量标准（CQS-1~6）及真引擎闭环发布清单

## 一句话经验

**“脚本自检通过 ≠ 可交付制造”**：从设计态进入实物制造态，必须同时通过**外部真引擎裁决（KiCad 9 CLI + 真实 STL 网格碰撞）**与**驾驶舱全量用户视角质检（CQS-1~6）**，消灭所有残留旧版本号、过期尺寸参数、幽灵 BOM 器件与占位固件代码。

## 来源与上下文

- 源自 Project 01（机械含羞草）v0.9.2 → v0.9.5 制造启动前全面审计：
  - 接入本机 KiCad 9.0.6 后，真引擎首轮即拦截 18 项（路线 B）/ 10 项（路线 A）真实短路与规则违规（详见 [LSN-0016](LSN-0016-2layer-pcb-grounding-pour-and-dru-rules.md) 第 5 节）；
  - 交付前文件审计暴露 `bom.csv` 封装滞后（`2.54mm` 未同步为 `2.00mm JST-PH`、残留无焊盘器件 `C2`）、`main.cpp` 传感器占位与路线 A 引脚映射缺失；
  - 驾驶舱（`guide/index.html`）全文扫描暴露 20+ 处隐藏在弹窗手册、3D 零件说明与 SVG 底部图例中的旧版残留（如 `v0.8.0`、`9/9 DRC`、`9 STL`、`R=28.5mm`、`6 颗 GND`）。

## 交付文档与交互驾驶舱质量标准（CQS-1 ~ CQS-6）

所有硬件项目在宣布“可进入实物制造”前，必须逐项通过以下 6 条硬标准（建议固化为发布前自动脚本）：

| 编号 | 质量维度 | 强制验收标准（Hard Gate） | 自动检查手段 |
|---|---|---|---|
| **CQS-1** | **版本号与核心计数单源一致** | 驾驶舱全页（含标题、徽章、弹窗手册、3D 零件卡、SVG 页脚、验收清单）无历史旧版本残留，STL 数量、门禁数量、过孔数与线宽必须与最新生成产物 100% 一致 | 正则扫描 `guide/index.html`（0 处过期版本/旧计数） |
| **CQS-2** | **物理参数零漂移** | 驾驶舱文字说明中的关键装配尺寸（如立柱分布圆 `R=27.0 mm`、后弦 `Y=78.0 mm`、线宽 `1.2 mm`、接插件 `2.00 mm JST-PH`）与 STL / PCB 几何完全一致 | 对比 `constraints.yaml` 与 HTML/文档关键尺寸 |
| **CQS-3** | **链接与交付件零断链** | 驾驶舱所有相对 `href` 指向的 STL、SVG、Gerber ZIP、`.kicad_pcb`、`.kicad_dru`、BOM CSV 与固件源码全部真实存在；零原始 `.md` 源码直链（人类可读文档统一弹窗或渲染页呈现） | HTML 链接审计脚本（`broken=0, raw_md=0`） |
| **CQS-4** | **真引擎裁决闭环** | 3D 结构须通过**真实导出 STL 网格碰撞门禁**（0 穿越 + 壳体/传动安全净距）；PCB 须通过 **KiCad 原生 `ZONE_FILLER` + `kicad-cli pcb drc`**（`errors=0, unconnected=0, via_dangling=0`）并产出可发板厂 Gerber ZIP | `verify_stl_assembly_gate.py` + `run_kicad_cli_gate.py` |
| **CQS-5** | **BOM ↔ PCB ↔ 固件三方 1:1 对齐** | 每条路线的 BOM 板载位号集合与 PCB JSON 器件集合完全相等（`missing=0, extra=0`）；固件引脚定义与 PCB 网络表 1:1 一致，无占位模拟传感器代码 | BOM-vs-PCB 集合比对脚本 + `platformio.ini` 多环境校验 |
| **CQS-6** | **实操制造书与影像反馈闭环** | 配备面向现场实操的《制造指导说明书》，每一关键工序提供**必拍照片/截图清单、文件命名规范与实测止损红线**，确保实物问题可精准回溯到具体版本与几何坐标 | 核查 `reproduction/manufacturing-guide.md` 与驾驶舱弹窗同步 |

## 适用与不适用条件

- 适用：所有从“设计完成态”迈向“EVT 实物打样/复刻”的 AI 数字制造开源硬件项目。
- 不适用：纯概念验证（PoC）或早期草图探索阶段（早期迭代不必强制要求 Gerber 与全套拍照说明书）。

## 反模式

- **只改数据不改文案**：更新了底层 JSON/STL/PCB，但忘了同步网页弹窗手册、零件描述卡和 SVG 底部图例，导致创客按旧参数买错料或钻错孔。
- **迷信自研检查脚本**：用自己写的 Python 校验代替 KiCad/切片软件等成熟工业引擎，遗漏底层走线穿通 PTH 焊盘等致命物理缺陷。
- **实物制造无影像记录**：装机出问题时只靠口头描述“这里有点卡”，缺少切片截图、焊接特写和通电电流照片，导致 AI 与工程师无法精准定位根因。

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-06 | Project 01 v0.9.5 制造启动前全面质检 | 首次建立 CQS-1~6 标准 | 一次性清零 20+ 处驾驶舱旧文案/尺寸漂移，完成双路线 KiCad 9.0.6 0 错误 Gerber + 1:1 BOM + 真 VL53L0X 固件交付 | — |
