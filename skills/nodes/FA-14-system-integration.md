---
id: FA-14
title: 系统集成
fab_baseline: [FA-14]
ai_crosscutting: [AI-00, AI-01, AI-02, AI-03, AI-04, AI-06]
dependencies: [FA-00, FA-16, FA-01, FA-05, FA-07, FA-03]
maturity: M1
evidence: E1
status: draft
last_verified: 2026-12-05
---

# FA-14｜系统集成

## 传统能力目标

把机械结构、自制 PCB、固件、供电与外壳集成为**可运行、可维护、可复现**的装置级系统：每个零件有专属位置、PCB 被可靠固定、导线用焊接或合规接插件连接并整齐排布、接口贴壳可插拔、装配顺序与测试方法可被他人照做。

> 官方口径（外部声明）：「PCB's are mounted, wires are soldered or connected with proper headers and/or connectors and neatly laid out and every part has it's dedicated place」；「线乱但能跑」明确不合格。

## AI 可承担的具体任务

- **包装与装配清单生成**：为每个零件给出专属位置与固定方式（螺丝/热熔螺母/卡扣/插槽），输出装配顺序与可维护性指标（拆下 N 块外板即可接触全部电子件与接插件）。
- **光学窗口设计规则**（来自 [LSN-0010](../../knowledge/lessons/LSN-0010-optical-sensor-window-and-light-leakage.md)）：定位开孔/沉台 + 透光片紧贴器件正前方 + 内侧挡光环/隔墙 + 可重复固定结构；开口尺寸按减少内壁反射取值；分体壳做止口防漏光；多器件阵列逐器件加隔墙；文档写明环境光假设与误判率。
- **线束与接插件设计**（来自 [LSN-0011](../../knowledge/lessons/LSN-0011-harness-connectors-and-serviceability.md)）：子组件之间必须可插拔；功率/信号分级（端子排、叉形端子、冷压端头、跳线到排针、JST/MC4 等）；统一热缩 + 套管 + 线夹或阻燃胶带走线；防呆接插件按器件真实线序核对（不能靠扭转线束纠错）；PCB 在接插件位于背面时应可免工具取出。
- **电子工程接线图与引脚映射表**：按 [RES-0013](../../research/RES-0013-fabacademy-wiring-diagram-and-doc-standards.md) 的判据产出——器件本体与封装、引脚号（两端都写）、逐针线色/线号、接插件规格与型号、电源轨与地、极性、走线与固定方式、与壳体开孔对应关系；配「功能 / 引脚名 / 引脚号」三列引脚表。
- **限位与回零的系统级参数**（来自 [LSN-0009](../../knowledge/lessons/LSN-0009-limit-switch-and-homing-envelope.md)）：回退量、回零方向软件行程上限、到位复核与失败重跑；限位开关数字输入必须上拉或下拉。
- **集成测试表**：电源测试（不掉电不重启）、机械装配测试（电子件与线束能装进壳体、壳体能合上且不对零件产生应力）、外设逐项测试、用户交互测试、环境/耐久测试。

## 所需上下文与输入

- `platform` / `genome`：外形、安装孔位、接口方位、供电预算与行为定义；
- 自制 PCB 的接口清单与引脚定义（[FA-05](FA-05-electronics-design.md)）、固件 pin 定义（[FA-03](FA-03-embedded-programming.md)）；
- 器件数据手册与接插件规格（型号、极性、线序、额定电流）；
- [context/lab-profile.md](../../context/lab-profile.md) 的设备、材料与工艺约束；
- 外部证据：[RES-0011](../../research/RES-0011-fabacademy-system-integration-window-limit-harness.md)、[RES-0012](../../research/RES-0012-fabacademy-kicad-2layer-bugs-and-rework.md)、[RES-0013](../../research/RES-0013-fabacademy-wiring-diagram-and-doc-standards.md)。

## 输出与文件格式

- 装配顺序与紧固件清单、线束 BOM（接插件型号、线色、长度、端头工艺）；
- 电子工程接线图（矢量图或交互页内图形）+ 引脚映射表；
- 集成测试表（测试项 / 判据 / 结果 / 证据链接）；
- 可维护性说明（可拆外板数量、可触及的接插件范围）；
- 人类检视界面：`projects/<project>/guide/index.html`（页内格式化呈现简介、使用说明、硬件软件清单与接线图，不链接裸 `.md`）。

## 工具链与版本

- 结构与装配：参数化 CAD 生成器 + 3D 刚体扫掠干涉校验（[FA-11](FA-11-mechanical-machine-design.md)）；
- 电子：KiCad 10.0.8（`kicad-cli`）与自制 2 层 PCB（[FA-05](FA-05-electronics-design.md)；FA-07 电子制造的技能卡待建）；
- 固件与回零：MCU 固件 + 回零/限位参数表；
- 文档与检视：单页交互式 HTML 指南（[LSN-0001](../../knowledge/lessons/LSN-0001-dual-surface-delivery.md)、[LSN-0007](../../knowledge/lessons/LSN-0007-interactive-3d-inspection-ux.md)）。

## 人类审核点

- **接线与极性**：电源极性、二极管方向、上拉/下拉位置、接插件线序必须由人逐条核对；
- **装配应力与可维护性**：壳体合上是否对零件产生应力、是否需要拆装才能接触接插件；
- **限流上电与连续运行**：限流通电、30 分钟连续运行与安全边界由人执行；修改安全边界参数属必须人工批准事项；
- **投板与采购**：不得由 AI 自动下单。

## 验证方法

- 集成测试表逐项勾选并附证据（照片/视频/日志）；
- 装配可达性检查（徒手或仅用常规工具能否接触全部接插件）；
- 光学窗口：环境光假设下的读数稳定性与误判率；
- 回零与限位：触发提前量、回退量、到位复核与重复性；
- 复现性测试（官方口径）：假设无网络、无人协助，仅凭归档即可复现。

## 已知失败与边界

- **外部实录（E1）**：搬运时拉断悬空限位线（提出改用接插件）；压接不到位造成不稳定且极难调试（需专用压接工具）；防呆接插件线序与焊盘相反只能重做 PCB；ToF 开孔过小与壳体内壁反射导致读数漂移；同型号 I²C 器件地址冲突（用 XSHUT 逐颗使能）；「线乱但能跑」被官方判为不合格；**2024 届补充**：线束失效清单（扯断走线 / 从接插件拉出导线→应力释放 / 防呆接插件被反插 / 绝缘不足短路 / 缺线缆引导与线束）、模块间用带键 + 螺纹锁紧连接器（GX-16 4 芯 / 21 AWG）、结构须为线缆出口预留空间、壳内用导墙定位 PCB 并为 ToF 开无遮挡窗口。
- **本地相关但未升级**：本项目的 4 项系统集成缺陷（限位越界与线从柱顶穿出、视窗黑片浮贴、PCB T 型断线、指南缺简介与使用说明）尚未返工，故本卡保持 `evidence: E1` / `status: draft`。
- **AI 边界**：不得凭记忆补接插件型号、线序与引脚号；不得用软件框图替代电子工程接线图。
- 数值边界：可维护性指标（N 块外板）、开口尺寸、线束固定方式均需按具体结构取值，本卡不给出通用门限。

## 评价指标

- 首次装配成功率、接线错误数、集成测试一次通过率、排障平均时间、可维护性指标达成度、连续运行时长、复现所需外部信息量。

## 关联实验与项目

- 实验：暂无（下一步应补一次「接线图 + 集成测试表」的最小验证）。
- 项目：[Fab Genome 造物基因](../../projects/01-fab-genome/experiment-plan.md)（FA-14 是首项目纵向切片的集成环节，见 [技能树 §5](../skill-tree-v0.1.md)）。

## 来源

- [RES-0011（系统集成：传感器视窗、限位安装与线束）](../../research/RES-0011-fabacademy-system-integration-window-limit-harness.md)
- [RES-0012（2 层板高频 Bug、铣削公差与返工）](../../research/RES-0012-fabacademy-kicad-2layer-bugs-and-rework.md)
- [RES-0013（标准电子工程接线图与文档首页／使用说明范式）](../../research/RES-0013-fabacademy-wiring-diagram-and-doc-standards.md)
- [LSN-0009](../../knowledge/lessons/LSN-0009-limit-switch-and-homing-envelope.md)、[LSN-0010](../../knowledge/lessons/LSN-0010-optical-sensor-window-and-light-leakage.md)、[LSN-0011](../../knowledge/lessons/LSN-0011-harness-connectors-and-serviceability.md)、[LSN-0012](../../knowledge/lessons/LSN-0012-pcb-net-connectivity-and-milling-tolerance.md)
- 官方评估标准（2025）：[System Integration](https://fabacademy.org/2025/nueval/system_integration.html)、[Final Project Requirements](https://fabacademy.org/2025/nueval/project_requirements.html)
- 证据管线：[knowledge/harvest/README.md](../../knowledge/harvest/README.md)（2024–2026 三届学员实录，外部声明 E1；三届合计 79 条抽取 / 38 位独立学员）

## 下一步

1. 把「接线图判据 + 集成测试表 + 可维护性指标」做成模板检查表，供后续项目直接套用；
2. 在机械含羞草返工时按本卡规则执行（限位立柱包络、视窗沉台与挡光环、电子工程接线图、指南首页简介与使用说明），并把实测结果回写为本地证据；
3. ~~待 2024 届抓取完成后做跨届交叉验证~~ **已完成**：2024 届定向补抽已落盘（`extractions-2024.jsonl`），线束/视窗/PCB 连通性三类均获第三年独立证据，结论已回写 LSN-0009～0012 与 RES-0011/0012；本卡仍保持 `evidence: E1` / `status: draft`。
