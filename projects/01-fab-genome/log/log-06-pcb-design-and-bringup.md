---
id: LOG-06
title: Log 06｜自制 2 层 XIAO 底座 PCB 设计任务书、BOM 与限流通电测试方案
project: 01-fab-genome
fab_modules: [FA-05, FA-07]
ai_crosscutting: [AI-01, AI-04, AI-07]
status: in-progress
evidence: E1
date: 2026-12-04
---

# Log 06｜自制 2 层 XIAO 底座 PCB 设计任务书、BOM 与限流通电测试方案

> **本节一句话总结：** 完成共用底座 `60 × 45 mm` 2 层 XIAO ESP32-S3 载板的电源树、逐针引脚分配、可采购 `0805` 手焊 BOM、布局分区矢量图以及投板前人工审查与首次限流通电测试单；严格遵守项目红线，在完成真实打样、焊接与板级实测前保持 `in-progress / E1`。

## 1. 本节目标与想法

- **对应 Fab Academy 模块**：`FA-05` Electronics Design + `FA-07` Electronics Production。
- **为什么自制 PCB 必须有真实系统功能**：按照项目总方案要求，这块板不是“把排针引出来”的装饰转接板，而是承担 4 项真实系统集成职责：(1) USB 5 V 过流（500 mA PPTC）与防反接保护；(2) 舵机 `470 µF` / LED `100 µF` 动力去耦防止 ESP32 欠压复位；(3) 3.3 V 传感轨与 5 V 动力轨严格隔离；(4) `60 × 45 mm` 机械定位孔与 6 个板级测试点。

## 2. 电源树与 60 × 45 mm PCB 布局分区

![自制 2 层 XIAO 底座 PCB 电源树与布局分区图](assets/log-06-pcb-block-diagram.svg)

核心设计约束（详见 [pcb-design-brief.md](../electronics/pcb/pcb-design-brief.md)）：
- **封装来源**：强制使用 [RES-0004（Seeed OPL KiCad Library）](../../../research/RES-0004-seeed-opl-kicad-library.md)，且 XIAO 通过 `2×7 2.54 mm` 排母插接，方便调试与更换。
- **手焊友好**：全部阻容采用 `0805`（禁用 `0201`），完整 BOM 见 [bom.csv](../electronics/pcb/bom.csv)。
- **投板与上电硬门禁**：严格按 [pre-fab-checklist.md](../electronics/pcb/pre-fab-checklist.md) 逐项打勾——`kicad-cli` 0 ERC/DRC → 人工核对板厂 3D 预览 → 裸板通断测试 → **可调限流电源 `5.0 V / 150 mA` 空载首次通电**。

## 3. AI 协作实录

| 环节 | 交给 AI 的任务与上下文 | AI 产出 | 人工审核与修改（采纳／改写／否决） |
|---|---|---|---|
| 电源树、BOM 与检查表设计 | 基于 `platform-v0.1.json` 与调研避坑结论生成 PCB 任务书、BOM、SVG 布局图与审查单 | 产出 `pcb-design-brief.md`、`bom.csv`、`pre-fab-checklist.md` 与 `log-06-pcb-block-diagram.svg` | 待人工在 KiCad 10 中完成原理图与 Layout 绘制、逐针核对并批准投板 |

## 4. 验证与踩坑记录

- **当前状态**：电子架构、BOM 与板级测试矩阵已齐备；KiCad 源文件、ERC/DRC 报告、实板焊接照片与 30 分钟连续运行数据待人工完成阶段 B 制板后补录。

## 5. 可复现源文件清单

- PCB 设计任务书：[pcb-design-brief.md](../electronics/pcb/pcb-design-brief.md)
- 物料清单：[bom.csv](../electronics/pcb/bom.csv)
- 投板前审查与限流通电检查表：[pre-fab-checklist.md](../electronics/pcb/pre-fab-checklist.md)
- 电源树与布局分区矢量图：[assets/log-06-pcb-block-diagram.svg](assets/log-06-pcb-block-diagram.svg)

## 6. 本节沉淀（反哺技能树与知识库）

- **“先写任务书与限流测试单，再画原理图”**：把电源隔离红线（舵机严禁接 `3V3`）、测试点清单（`TP_5V` 等 6 点）与 `0805` 手焊下限提前固化为文档，能有效防止在 KiCad 或 AI 辅助画图时遗漏保护器件。
