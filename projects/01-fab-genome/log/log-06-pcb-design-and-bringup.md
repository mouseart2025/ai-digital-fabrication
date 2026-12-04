---
id: LOG-06
title: Log 06｜自制 2 层 XIAO 底座 PCB 生成管线、KiCad 板文件与限流通电方案
project: 01-fab-genome
fab_modules: [FA-05, FA-07]
ai_crosscutting: [AI-01, AI-02, AI-04, AI-07]
status: in-progress
evidence: E1
date: 2026-12-04
---

# Log 06｜自制 2 层 XIAO 底座 PCB 生成管线、KiCad 板文件与限流通电方案

> **本节一句话总结：** 补齐了 PCB 参数化绘图与显示管线（[generate_pcb.py](../generators/generate_pcb.py)），直接从 `platform-v0.1.json` 生成可直接在 KiCad 10 打开审阅的 2 层板文件（[mimosa-base.kicad_pcb](../electronics/pcb/mimosa-base.kicad_pcb)）、高精度 1:1 FR-4 渲染图与网页交互式分层检查器；在完成人工 KiCad DRC 复核、真实打样与限流通电前，严守红线保持 `in-progress / E1`。

## 1. 本节目标与想法

- **对应 Fab Academy 模块**：`FA-05` Electronics Design + `FA-07` Electronics Production。
- **解决“看不到板子长啥样”的痛点**：通过 [generate_pcb.py](../generators/generate_pcb.py) 建立与 2D/3D CAD 同源的 PCB 生成与可视化管线，将 `60 × 45 mm` 板框、4 个 M3 安装孔（`52 × 37 mm`）、13 个真实器件封装、17 条顶/底层铜线（`F.Cu` / `B.Cu`）与 6 个测试点一次性导出为 KiCad 源文件与网页分层视图。

## 2. 2 层 PCB 1:1 渲染图与电源树

![机械含羞草 60x45mm 2 层 PCB 渲染图](../electronics/pcb/mimosa-base-render.svg)

![自制 2 层 XIAO 底座 PCB 电源树与布局分区图](assets/log-06-pcb-block-diagram.svg)

核心设计约束（详见 [pcb-design-brief.md](../electronics/pcb/pcb-design-brief.md)）：
- **可在浏览器分层交互检查**：打开 [3D 交互式产品与 PCB 分层指南](../guide/index.html) 即可开关绿油阻焊、顶层/底层铜线、丝印与高亮任意电源/信号网络。
- **手焊友好**：全部阻容采用 `0805`（禁用 `0201`），XIAO 通过 `2×7 2.54 mm` 排母插接，完整 BOM 见 [bom.csv](../electronics/pcb/bom.csv)。
- **投板与上电硬门禁**：严格按 [pre-fab-checklist.md](../electronics/pcb/pre-fab-checklist.md) 逐项签字——在 KiCad 10 中核验 `Seeed-Studio/OPL_Kicad_Library` 官方封装并执行 `kicad-cli` 0 ERC/DRC → 核对板厂 3D 预览 → 裸板通断 → **可调限流电源 `5.0 V / 150 mA` 空载首次通电**。

## 3. AI 协作实录

| 环节 | 交给 AI 的任务与上下文 | AI 产出 | 人工审核与修改（采纳／改写／否决） |
|---|---|---|---|
| 电源树与检查表 | 基于 `platform-v0.1.json` 生成 PCB 任务书、BOM 与限流通电检查表 | 产出 `pcb-design-brief.md`、`bom.csv`、`pre-fab-checklist.md` | 人工指出缺少真实 PCB 绘图与显示管线，要求补齐可视化与 KiCad 导出 |
| PCB 生成与分层显示管线 | 编写零依赖 PCB 布局脚本，输出 `.kicad_pcb`、渲染 SVG 与网页分层交互器 | 产出 `generate_pcb.py`、`mimosa-base.kicad_pcb`、`mimosa-base-render.svg` 与交互式分层检查器 | 明确标注为 KiCad 审阅草案，投板前必须人工在 KiCad 10 过 ERC/DRC 与官方封装复核 |

## 4. 验证与踩坑记录

- **已完成的数字验证**：`generate_pcb.py` 内置板边安全裕量校验（所有器件距板边 `≥ 1.5 mm`），成功输出 13 器件、17 条铜线、6 测试点与 4 个 M3 孔。
- **待人工物理验证**：KiCad 10 实际 `kicad-cli pcb drc` 校验、板厂打样、焊接与 30 分钟连续运行数据待阶段 B 完成后补录。

## 5. 可复现源文件清单

- PCB 参数化生成脚本：[generate_pcb.py](../generators/generate_pcb.py)
- KiCad 8/9/10 板文件草案：[mimosa-base.kicad_pcb](../electronics/pcb/mimosa-base.kicad_pcb)
- 1:1 真实感 PCB 渲染图：[mimosa-base-render.svg](../electronics/pcb/mimosa-base-render.svg)
- PCB 布局数据 JSON：[mimosa-base-layout.json](../electronics/pcb/mimosa-base-layout.json)
- 设计任务书 / BOM / 审查单：[pcb-design-brief.md](../electronics/pcb/pcb-design-brief.md)、[bom.csv](../electronics/pcb/bom.csv)、[pre-fab-checklist.md](../electronics/pcb/pre-fab-checklist.md)

## 6. 本节沉淀（反哺技能树与知识库）

- **硬件文档不能只靠文字和框图**：哪怕在投板审查之前，也应让生成器直接输出可分层开关的 PCB 视图与 `.kicad_pcb` 草案，人眼一眼就能核对连接器朝向、安装孔位置和动力轨走向。
