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

- **约束文件先行（`constraints.yaml`）与代码化结构布局**：先由人类审定 `constraints.yaml`（外形、安装孔、工艺最小线宽/间距、丝印规则、去耦半径），再驱动生成器产出圆形/贴壳异形 2 层 PCB（如 [generate_pcb.py](../../projects/01-fab-genome/generators/generate_pcb.py)），按 3D 物理方位四象限分区（强电动力 / 静音传感 / 中心灯光 / 限位开关），并采用底层整面 GND 铺铜与 45° 倒角走线。
- **九项确定性门禁与完整丝印设计管线**：在原有 6 项硬 DRC（0 同层短路、0 悬空焊盘、0 Courtyard 重叠、0 90° 拐角、全铜皮距铣边 `≥ 0.8 mm`、网络连通图零孤岛）基础上，新增 **#7 完整丝印（Pin-1、极性、逐脚定义、板名/版本/接口箭头）与防压焊盘（`≥ 0.15 mm`）**、**#8 `F.CrtYd` 输出与去耦电容距离校验**、**#9 GND 连续性与回流过孔核查**（依据 [RES-0012](../../research/RES-0012-fabacademy-kicad-2layer-bugs-and-rework.md)、[LSN-0012](../../knowledge/lessons/LSN-0012-pcb-net-connectivity-and-milling-tolerance.md)、[RES-0014](../../research/RES-0014-ai-pcb-design-2026-landscape-and-dual-engine.md)、[LSN-0013](../../knowledge/lessons/LSN-0013-constraints-first-silkscreen-pipeline-and-3d-single-source.md)）。

## 所需上下文与输入

- 经阶段 A 原型冻结的 `platform-v0.1.json` 与 `electronics/pcb/constraints.yaml`、官方 [Seeed-Studio/OPL_Kicad_Library](../../research/RES-0004-seeed-opl-kicad-library.md) 或立创商城真实封装库、以及 [context/lab-profile.md](../../context/lab-profile.md) 与 [RES-0010](../../research/RES-0010-circular-structural-pcb-and-2layer-layout-rules.md) 中的板厂 DFM 规则。

## 输出与文件格式

- 约束文件（`constraints.yaml`）、KiCad 源文件（`.kicad_sch`、`.kicad_pcb`）、BOM、CPL、Gerber/Drill、ERC/DRC JSON 报告、带丝印层矢量/网页检视图与 3D `STEP`。

## 工具链与版本

- **开源/铣板引擎**：`KiCad 10.0.8`（`kicad-cli`）+ `Seeed-Studio/OPL_Kicad_Library` + `Seeed kicad-mcp-server`（见 [RES-0002](../../research/RES-0002-kicad10-cli-and-mcp.md)、[RES-0004](../../research/RES-0004-seeed-opl-kicad-library.md)）；
- **国内打样/SMT 引擎**：嘉立创 EDA 专业版 + `easyeda-api-skill`（Agent Skill 标准）/ MCP Server（`jlcmcp`、`jlceda`、`easyeda-agent`）+ 内置 AI 助手扩展（三档教学梯度见 [RES-0014](../../research/RES-0014-ai-pcb-design-2026-landscape-and-dual-engine.md)）；
- **零依赖参数化原型引擎**：[generate_pcb.py](../../projects/01-fab-genome/generators/generate_pcb.py)（`constraints.yaml` 驱动 + 九项确定性门禁 + 完整 `F.SilkS`/`F.CrtYd` 导出）；
- AI 辅助候选：`atopile v0.15.9`、`diodeinc/pcb v0.4.107`（见 [RES-0003](../../research/RES-0003-atopile-and-diode-zener.md)）。

## 人类审核点

- **约束先行签核（G1）**：人工核定电源树、叠层、丝印清晰度、USB-C 齐平开孔与 M3 安装孔净距；
- **逐针核对原理图、极性与丝印（G2）**：确认 XIAO 邮票孔/排针方式、器件 Courtyard 与启动 strapping 引脚、极性与 Pin-1 丝印无压焊盘；
- **投板放行签字（G3）**：人工核对板厂 Gerber/SMT 3D 预览，AI 不得自动下单投板。

## 验证方法

- 自动九项确定性门禁（短路/悬空/Courtyard/45°/板边/网络连通图/丝印防压焊盘/去耦距离/GND 连续性）+ `kicad-cli` 或嘉立创原生 0 ERC / 0 DRC 错误 + 人工审查表 + 板厂 DFM 预览 + 实物限流通电与板级测试（FA-07）。
- **铺铜前清零未连接项**：铺铜（Fill Zones）会掩盖未连接状态，必须在铺铜之前清零 DRC 的 Unconnected items，并用 ratsnest 复核（依据 [RES-0012](../../research/RES-0012-fabacademy-kicad-2layer-bugs-and-rework.md)）。

## 已知失败与边界

- [SchGen](../../research/RES-0008-schgen-pcbschemagen-embedgym.md) 表明 LLM 直接写原始 KiCad 文件仅 `10.53%` 有效（网表准确 `0.53%`）；[OmniLayout](../../research/RES-0014-ai-pcb-design-2026-landscape-and-dual-engine.md) 表明多模态模型直接布局普遍出现 5 个以上器件重叠；
- Project 01 实测暴露出“只查 0 短路不查 Courtyard”会导致电解电容压住插座与 M3 安装孔、出现 90° 直角与无底层铺地，且缺失丝印设计管线会导致创客无法照板焊接，必须执行 [LSN-0008](../../knowledge/lessons/LSN-0008-circular-structural-pcb-and-layout-drc.md) 与 [LSN-0013](../../knowledge/lessons/LSN-0013-constraints-first-silkscreen-pipeline-and-3d-single-source.md) 九项门禁；
- 引脚幻觉是 AI 废板头号原因，0 DRC 仅证明几何可造而不代表电气正确；复杂多路电源/RF/EMC/高速 SI-PI 均不可委托 AI；
- **“焊盘悬空”类检查不覆盖网络拓扑**：2024–2026 三届 Fab Academy 学员实录显示，同一网络多引脚只连一部分、布局修改后铺铜区与地断开、网络标签只打一端，都会通过“0 悬空焊盘”检查却导致整机不上电（见 [RES-0012](../../research/RES-0012-fabacademy-kicad-2layer-bugs-and-rework.md)、[LSN-0012](../../knowledge/lessons/LSN-0012-pcb-net-connectivity-and-milling-tolerance.md)）；
- **铣板间距门禁须按目标工艺取值**：Kochi 实测最小间距 ≥ 17 mil、Ilmenau 实测最小间距 0.1778 mm（设计取 0.2 mm），远严于板厂 6/6 mil；走线间距等于刀径会导致铣后短路（同上）。

## 评价指标

- 封装与引脚错误数、Courtyard 零重叠率、丝印零压焊盘率、板次（revision count）、人工审查发现的致命缺陷数、首次限流通电通过率。

## 关联实验与项目

- 实战记录：[Log 06（自制 2 层 PCB 设计与测试）](../../projects/01-fab-genome/log/log-06-pcb-design-and-bringup.md)、[LSN-0008](../../knowledge/lessons/LSN-0008-circular-structural-pcb-and-layout-drc.md)、[LSN-0012](../../knowledge/lessons/LSN-0012-pcb-net-connectivity-and-milling-tolerance.md)、[LSN-0013](../../knowledge/lessons/LSN-0013-constraints-first-silkscreen-pipeline-and-3d-single-source.md)
- 项目：[Fab Genome 造物基因](../../projects/01-fab-genome/experiment-plan.md)

## 来源

- [RES-0002（KiCad 10 & MCP）](../../research/RES-0002-kicad10-cli-and-mcp.md)
- [RES-0003（atopile & Diode Zener）](../../research/RES-0003-atopile-and-diode-zener.md)
- [RES-0004（Seeed OPL KiCad Library）](../../research/RES-0004-seeed-opl-kicad-library.md)
- [RES-0008（SchGen & PCBSchemaGen）](../../research/RES-0008-schgen-pcbschemagen-embedgym.md)
- [RES-0010（圆形结构化 PCB 与 2 层布线 DFM 准则）](../../research/RES-0010-circular-structural-pcb-and-2layer-layout-rules.md)
- [RES-0012（Fab Academy 学员实录：2 层板高频 Bug、铣削公差与返工）](../../research/RES-0012-fabacademy-kicad-2layer-bugs-and-rework.md)
- [RES-0014（2026 AI PCB 设计生态、确定性验证闭环与创客空间双引擎接入调研）](../../research/RES-0014-ai-pcb-design-2026-landscape-and-dual-engine.md)

## 下一步

完成机械含羞草 v0.8.0 `constraints.yaml` + 9 项确定性门禁与完整丝印管线落地；本机安装 KiCad 或嘉立创 EDA 专业版后，使用真实封装库完成 ERC/DRC 复核并进入打样实测（升级至 `E2/E3`）。
