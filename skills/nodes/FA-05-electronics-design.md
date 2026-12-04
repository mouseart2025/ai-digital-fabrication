---
id: FA-05
title: 电路与 EDA
fab_baseline: [FA-05]
ai_crosscutting: [AI-01, AI-02, AI-04, AI-07]
dependencies: [FA-00, FA-16, FA-03]
maturity: M2
evidence: E1
status: researching
last_verified: 2026-12-03
---

# FA-05｜电路与 EDA

## 传统能力目标

根据系统供电与接口需求完成器件选型、原理图绘制、封装匹配、PCB Layout、ERC/DRC 检查，并导出可直接打样与装配的制造文件。

## AI 可承担的具体任务

- **代码化原理图与断言**：使用 `atopile` 或 `Diode Zener` 等 DSL 编写电源轨、上拉电阻、保护电路与接口连接草案，同步至 KiCad 10。
- **确定性检查与导出**：调用 `kicad-cli sch erc` / `pcb drc` 解析报错、查询 LCSC/JLCPCB 库存，并自动导出 Gerber/Drill/BOM/CPL/`STEP`。

## 所需上下文与输入

- 经阶段 A 原型冻结的 `platform-v0.1.json` 接口与实测电流预算、官方 [Seeed-Studio/OPL_Kicad_Library](../../research/RES-0004-seeed-opl-kicad-library.md) 封装库、以及 [context/lab-profile.md](../../context/lab-profile.md) 中的板厂工艺规则。

## 输出与文件格式

- KiCad 10 源文件（`.kicad_sch`、`.kicad_pcb`）、BOM、CPL、Gerber/Drill、ERC/DRC JSON 报告与 3D `STEP`。

## 工具链与版本

- 底座：`KiCad 10.0.8`（`kicad-cli`）+ `Seeed-Studio/OPL_Kicad_Library`（见 [RES-0002](../../research/RES-0002-kicad10-cli-and-mcp.md)、[RES-0004](../../research/RES-0004-seeed-opl-kicad-library.md)）；
- AI 辅助候选：`KiCAD-MCP-Server v2.9.0`、`atopile v0.15.9`、`diodeinc/pcb v0.4.107`（见 [RES-0003](../../research/RES-0003-atopile-and-diode-zener.md)）。

## 人类审核点

- **逐针核对原理图与封装**：确认 XIAO 邮票孔/排针方式、USB-C 禁布区、启动 strapping 引脚与电源极性；
- **投板放行签字**：人工核对板厂 Gerber/SMT 3D 预览，AI 不得自动下单投板。

## 验证方法

- `kicad-cli` 0 ERC / 0 DRC 错误 + 人工原理图/封装审查表 + 板厂 DFM 预览 + 实物限流通电与板级测试（FA-07）。

## 已知失败与边界

- [SchGen](../../research/RES-0008-schgen-pcbschemagen-embedgym.md) 表明 LLM 直接写原始 KiCad 文件仅 `10.53%` 有效（网表准确 `0.53%`）；
- 引脚幻觉是 AI 废板头号原因，0 DRC 仅证明几何可造而不代表电气正确；复杂多路电源/RF/EMC 均不可委托 AI。

## 评价指标

- 封装与引脚错误数、板次（revision count）、人工审查发现的致命缺陷数、首次限流通电通过率。

## 关联实验与项目

- 实验：待执行 `EXP-0105`（自制 PCB 设计、制造与测试）
- 项目：[Fab Genome 造物基因](../../projects/01-fab-genome/experiment-plan.md)

## 来源

- [RES-0002（KiCad 10 & MCP）](../../research/RES-0002-kicad10-cli-and-mcp.md)
- [RES-0003（atopile & Diode Zener）](../../research/RES-0003-atopile-and-diode-zener.md)
- [RES-0004（Seeed OPL KiCad Library）](../../research/RES-0004-seeed-opl-kicad-library.md)
- [RES-0008（SchGen & PCBSchemaGen）](../../research/RES-0008-schgen-pcbschemagen-embedgym.md)

## 下一步

待 `EXP-0104` 冻结 XIAO + Grove 供电与接口需求后，在 `EXP-0105` 中完成原理图、人工审查清单与 `kicad-cli` 自动 ERC/DRC 门禁验证。
