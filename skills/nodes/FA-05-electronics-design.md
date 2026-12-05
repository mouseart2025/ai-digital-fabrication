---
id: FA-05
title: 电路与 EDA
fab_baseline: [FA-05]
ai_crosscutting: [AI-01, AI-02, AI-04, AI-07]
dependencies: [FA-00, FA-16, FA-03]
maturity: M2
evidence: E1
status: researching
last_verified: 2026-12-05
---

# FA-05｜电路与 EDA

## 传统能力目标

根据系统供电与接口需求完成器件选型、原理图绘制、封装匹配、PCB Layout、ERC/DRC 检查，并导出可直接打样与装配的制造文件。

## AI 可承担的具体任务

- **代码化原理图与结构化布局**：根据 `platform` 与外壳几何生成圆形/贴壳异形 2 层 PCB（如 [generate_pcb.py](../../projects/01-fab-genome/generators/generate_pcb.py)），按 3D 物理方位四象限分区（强电动力 / 静音传感 / 中心灯光 / 限位开关），并采用底层整面 GND 铺铜与 45° 倒角走线。
- **五项硬 DRC 断言与导出**：自动校验 0 同层短路、0 悬空焊盘、0 器件/安装孔 Courtyard 重叠、0 90° 直角折线、全铜皮距铣边 `≥ 0.8 mm`，同步导出 `.kicad_pcb`、渲染图与 BOM，再交由 `kicad-cli` / 人工复核。

## 所需上下文与输入

- 经阶段 A 原型冻结的 `platform-v0.1.json` 接口与实测电流预算、官方 [Seeed-Studio/OPL_Kicad_Library](../../research/RES-0004-seeed-opl-kicad-library.md) 封装库、以及 [context/lab-profile.md](../../context/lab-profile.md) 与 [RES-0010](../../research/RES-0010-circular-structural-pcb-and-2layer-layout-rules.md) 中的板厂 DFM 规则。

## 输出与文件格式

- KiCad 10 源文件（`.kicad_sch`、`.kicad_pcb`）、BOM、CPL、Gerber/Drill、ERC/DRC JSON 报告与 3D `STEP`。

## 工具链与版本

- 底座：`KiCad 10.0.8`（`kicad-cli`）+ `Seeed-Studio/OPL_Kicad_Library`（见 [RES-0002](../../research/RES-0002-kicad10-cli-and-mcp.md)、[RES-0004](../../research/RES-0004-seeed-opl-kicad-library.md)）；
- 参数化零依赖原型生成：[generate_pcb.py](../../projects/01-fab-genome/generators/generate_pcb.py)（含五项布局与 Courtyard 硬断言）；
- AI 辅助候选：`KiCAD-MCP-Server v2.9.0`、`atopile v0.15.9`、`diodeinc/pcb v0.4.107`（见 [RES-0003](../../research/RES-0003-atopile-and-diode-zener.md)）。

## 人类审核点

- **逐针核对原理图与封装**：确认 XIAO 邮票孔/排针方式、USB-C 齐平外壳开孔、器件 Courtyard 与 M3 安装孔净距、启动 strapping 引脚与电源极性；
- **投板放行签字**：人工核对板厂 Gerber/SMT 3D 预览，AI 不得自动下单投板。

## 验证方法

- 自动五项布局 DRC（短路/悬空/Courtyard/45°/板边）+ `kicad-cli` 0 ERC / 0 DRC 错误 + 人工原理图/封装审查表 + 板厂 DFM 预览 + 实物限流通电与板级测试（FA-07）。

## 已知失败与边界

- [SchGen](../../research/RES-0008-schgen-pcbschemagen-embedgym.md) 表明 LLM 直接写原始 KiCad 文件仅 `10.53%` 有效（网表准确 `0.53%`）；
- Project 01 实测暴露出“只查 0 短路不查 Courtyard”会导致电解电容压住插座与 M3 安装孔、出现 90° 直角与无底层铺地等问题，必须执行 [LSN-0008](../../knowledge/lessons/LSN-0008-circular-structural-pcb-and-layout-drc.md) 五项布局硬门禁；
- 引脚幻觉是 AI 废板头号原因，0 DRC 仅证明几何可造而不代表电气正确；复杂多路电源/RF/EMC 均不可委托 AI。

## 评价指标

- 封装与引脚错误数、Courtyard 零重叠率、板次（revision count）、人工审查发现的致命缺陷数、首次限流通电通过率。

## 关联实验与项目

- 实战记录：[Log 06（自制 2 层 PCB 设计与测试）](../../projects/01-fab-genome/log/log-06-pcb-design-and-bringup.md)、[LSN-0008](../../knowledge/lessons/LSN-0008-circular-structural-pcb-and-layout-drc.md)
- 项目：[Fab Genome 造物基因](../../projects/01-fab-genome/experiment-plan.md)

## 来源

- [RES-0002（KiCad 10 & MCP）](../../research/RES-0002-kicad10-cli-and-mcp.md)
- [RES-0003（atopile & Diode Zener）](../../research/RES-0003-atopile-and-diode-zener.md)
- [RES-0004（Seeed OPL KiCad Library）](../../research/RES-0004-seeed-opl-kicad-library.md)
- [RES-0008（SchGen & PCBSchemaGen）](../../research/RES-0008-schgen-pcbschemagen-embedgym.md)
- [RES-0010（圆形结构化 PCB 与 2 层布线 DFM 准则）](../../research/RES-0010-circular-structural-pcb-and-2layer-layout-rules.md)

## 下一步

在 KiCad 中导入 v0.6.0 `Ø78mm` 圆形结构板 `.kicad_pcb` 完成官方封装与 ERC/DRC 复核，进入 Gate 2 打样与限流通电实测（升级至 `E2/E3`）。
