---
id: LSN-0011
title: 线束、接插件与可维护性：子组件之间必须可插拔，线束必须有走线路径，接线必须有引脚级依据
type: lesson
source_experiments: []
source_projects: []
skills: [FA-14, FA-07, FA-16, FA-05]
applies_to_process: [system-integration, electronics-production, pcb-design, assembly]
applies_to_hardware: [jst-xh, jst-sh, qwiic-stemma-qt, terminal-block, mc4, xiao-esp32s3]
applies_to_tools: [kicad, python3]
lifecycle: draft
evidence: E1
created: 2026-12-05
last_reused: 2026-12-05
supersedes: []
---

# LSN-0011｜线束、接插件与可维护性

## 一句话经验

凡是要拆装、要搬运、要排障的机电产品，**每个子组件之间必须用接插件断开**、线束必须有走线路径与固定方式、接线必须有引脚级依据（引脚映射表 + 真实接线图）——悬空导线迟早会被拉断，而没有引脚号的框图无法据此接线或排障。

## 来源与上下文

外部一手实录（Fab Academy 2024–2026 学员，**外部声明 E1，本地未复现**）：

- [RES-0011 系统集成：传感器视窗、限位安装与线束](../../research/RES-0011-fabacademy-system-integration-window-limit-harness.md)（§3 汇总 13 条线束证据）
- [RES-0013 标准电子工程接线图与项目文档范式](../../research/RES-0013-fabacademy-wiring-diagram-and-doc-standards.md)（接线表达判据）
- 原子抽取：[extractions-2024.jsonl](../harvest/extractions-2024.jsonl)（`domain = wiring-harness` 2 条）、[extractions-2025.jsonl](../harvest/extractions-2025.jsonl)（7 条）、[extractions-2026.jsonl](../harvest/extractions-2026.jsonl)（6 条）
- 涉及学员（独立来源）：bangor/megan-round、aalto/sara-kutkova（2024）；reykjavik/magnus-petursson、kochi/akash-edamana、isafjordur/johannes-andresson、leon/david-fernandez、bottrop/annasophia-brokuf（2025）；bottrop/nico-freiherr、aalto/tomi-nieminen、charlotte/maxwell-negrin（2026）

## 预期与实际（外部学员观察）

- 预期：模块之间用导线直接焊死最省事，能跑就行。
- 实际：
  - 搬运机器时**把顶部限位开关的线拉断**（焊接赶工 + 线束悬空）；学员结论是“如果每个部件之间有接插件而不是悬垂线就不会出这事”（magnus-petursson）。
  - 压接不到位的总线电缆会造成**不稳定且极难调试**的连接，必须用专用压接工具（sara-kutkova，导师评审意见）。
  - 防呆接插件（STEMMA QT）线序与焊盘相反时**无法靠扭转线束纠正，只能重做 PCB**（tomi-nieminen）。
  - 官方评估标准明确判定“线乱但能跑”**不合格**，必须整理走线并使用接插件（[Fab Academy 2025 评估标准](https://fabacademy.org/2025/nueval/project_requirements.html)）。
- 是数字结果还是实物结果：实物结果（断线、重做 PCB）+ 官方评估口径。

## 原始证据

| 事实 | 要点 | 来源 |
|---|---|---|
| 搬运拉断限位线 → 提出改用接插件 | 4 组线进 PCB 盒 | [reykjavik/magnus-petursson week16](https://fabacademy.org/2025/labs/reykjavik/students/magnus-petursson/assignments/week16/) |
| 压接需专用工具，否则连接不稳定难调试 | — | [aalto/sara-kutkova 2024 week16](https://fabacademy.org/2024/labs/aalto/students/sara-kutkova/documentation/week16/) |
| 线缆要有走线路径 + 可插拔接插件便于排障 | 多数位置用 JST | [kochi/akash-edamana week15](https://fabacademy.org/2025/labs/kochi/students/akash-edamana/Template/Week_15.html) |
| PCB 插槽 + 重力压住，便于徒手取出接触背面接插件 | 壳内线束待固定到壁面（自评待改进） | [isafjordur/johannes-andresson week16](https://fabacademy.org/2025/labs/isafjordur/students/johannes-andresson/assignments/week16/) |
| 线束分级：端子排/叉形端子/跳线到排针；热缩 + 编织套管 + 背胶线夹 | 拆 3 块外面板即可检修全部电子件 | [leon/david-fernandez week16](https://fabacademy.org/2025/labs/leon/students/david-fernandez/assignments/week16.html) |
| 24 V 电源线压冷压端头；按接线图系统接线 | — | [bottrop/annasophia-brokuf week13](https://fabacademy.org/2025/labs/bottrop/students/annasophia-brokuf/assignments/13/) |
| 阻燃绝缘胶带做走线引导与固定；PCB 仍可拆下再装回 | — | [bottrop/nico-freiherr week20](https://fabacademy.org/2026/labs/bottrop/students/nico-freiherr/assignments/Week_20/week20/) |
| 防呆接插件线序错 → 只能重做 PCB；接插件是线缆方案薄弱环节 | — | [aalto/tomi-nieminen final project](https://fabacademy.org/2026/labs/aalto/students/tomi-nieminen/final-project.html) |
| 限位开关在 PCB 上有专用排针 | 3 对 + 1 个 6×1 | [charlotte/maxwell-negrin week15](https://fabacademy.org/2026/labs/charlotte/students/maxwell-negrin/weeks/week15/week15/) |
| 焊接前先画接线草图 | — | [bottrop/annasophia-brokuf 2026 week13](https://fabacademy.org/2025/labs/bottrop/students/annasophia-brokuf/assignments/13-2026/) |
| 线束失效清单：扯断走线 / 从接插件拉出导线（→ 应力释放）/ 防呆接插件被反插 / 绝缘不足短路 / 缺线缆引导与线束 | 器件侧另有电机反向保护二极管、稳压器反接、处理器过压、瞬态保护 | [bangor/megan-round week17](https://fabacademy.org/2024/labs/bangor/students/megan-round/assignments/week17.html) |
| 模块间用带键 + 螺纹锁紧的连接器；结构为线缆出口预留空间 | GX-16 4 芯航插，21 AWG | [bangor/megan-round week17](https://fabacademy.org/2024/labs/bangor/students/megan-round/assignments/week17.html) |

## 根因与替代解释

- 已确认根因：①模块间用悬空导线直连，没有接插件与应力释放；②压接工艺不可控；③带键接插件的真实线序未在原理图阶段核对；④壳内线束没有固定路径，搬运时受力集中在焊点。
- 未排除的解释：magnus-petursson 的断线同时与“赶工焊接不良”有关，接插件只能解决拉拽问题，不能替代焊接质量。
- **跨届交叉验证结果（2024–2026）**：「模块间必须可插拔 + 应力释放 + 防呆接插件」已由三届独立学员验证（2024 megan-round 失效清单与 GX-16 键控航插；2025 magnus-petursson 断线改接插件；2026 tomi-nieminen 线序错重做 PCB）。「结构需为线缆出口预留空间」目前由 2024 megan-round 一例明确表述，与本仓库机械含羞草“橙线从立柱顶穿出”同类，本地返工时可作为直接依据。

## 修复与复测

- 外部学员的修复：改用 JST 等接插件、专用压接工具、冷压端头、热缩 + 套管 + 线夹、阻燃胶带走线、PCB 插槽化、接线草图前置。
- **本地复测：尚未进行**（本卡为 E1 外部声明）。本项目的接线图与过线结构返工将按本卡规则执行并回写。

## 可复用规则

1. **子组件之间必须可插拔**：任何需要单独拆装的模块，其线束必须能断开；禁止悬空导线跨模块。
2. **线束必须有路径与固定**：线夹/套管/热缩/胶带任选其一，但必须在结构上给出位置；功率线端头用冷压端头 + 压接工具。
3. **结构必须为线缆出口预留空间**：线从器件哪一侧出、壳体/立柱/隔板就在哪一侧留出通道或过线槽，禁止“导线穿墙”或从零件顶面硬穿出（2024 megan-round：因电机线从本体后方出线，必须在电机旁预留出线空间）。
4. **防呆接插件按真实线序核对**：带键连接器不能靠扭转线束纠错，线序错即返工。
5. **PCB 可维护**：接插件在背面时，PCB 应可免工具取出；固定方式不得牺牲可拆性。
6. **接线必须有引脚级依据**：引脚映射表（功能 / 引脚名 / 引脚号）+ 真实器件接线图（引脚号、逐针线色、接插件规格、电源地与极性、走线与固定、与壳体开孔对应）。判据见 [RES-0013](../../research/RES-0013-fabacademy-wiring-diagram-and-doc-standards.md)。
7. **可维护性写成指标**：“拆下 N 块外板即可接触全部电子件与接插件”。
8. **官方口径**：“线乱但能跑”不合格——走线整理与接插件使用是系统集成的验收项。

## 适用与不适用条件

- 适用：需要拆装、搬运、排障的桌面机电产品；多外设（限位、电机、显示、传感器）系统。
- 不适用：一次性、不可维修的灌封产品（此时应改用焊接 + 灌封并明确不可维修）。
- 数值边界：接插件选型需按电流、线径与插拔次数取值，本卡不给出具体型号门限。

## 反模式

- **悬空导线跨模块**：省了接插件，代价是断线与排障困难。
- **手工压接不用工具**：故障表现为偶发、难复现。
- **只看软件框图接线**：没有引脚号与线色，无法核对也无法排障。
- **接插件全靠扭转线束纠错**：带键连接器做不到。

## 资产更新

- 技能卡：[FA-14 系统集成](../../skills/nodes/FA-14-system-integration.md)（本轮已建 draft，E1）待回写本卡规则；FA-07（电子制造）、FA-16（需求/BOM/评价）本仓库当前仍无对应技能卡。
- 模板／检查表：建议在 `templates/` 增加“线束与接线检查表”（接插件清单、线色表、走线路径、可维护性指标）。
- Genome／生成器：接插件与线束应作为可校验字段（每束线的接插件规格、穿线通道）。
- 研究队列：无。
- 教学或人类最低能力清单：读懂并绘制电子工程接线图应列入系统集成最低能力。

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-05 | 首次建卡（外部来源聚合） | — | — | — |

至少一次跨任务复用并记录后，才考虑从 `draft` 晋级为 `validated_pattern`；本卡当前无本地证据，不得升级为 E2/E3。

## 失效与替代

- 何时失效：全焊接 + 灌封的不可维修产品；或改用板对板连接器集成度极高的模组（此时线束问题转为 PCB 接口问题）。
- 替代关系：与 [LSN-0009](LSN-0009-limit-switch-and-homing-envelope.md)、[LSN-0010](LSN-0010-optical-sensor-window-and-light-leakage.md) 互补。
