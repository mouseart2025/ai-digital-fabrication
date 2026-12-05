---
id: LSN-0012
title: PCB 网络连通性与铣削公差：几何修饰会静默断开网络，必须用网络连通图断言而不是只看“焊盘悬空”
type: lesson
source_experiments: []
source_projects: []
skills: [FA-05, FA-07, FA-03]
applies_to_process: [pcb-design, electronics-production, embedded]
applies_to_hardware: [xiao-esp32s3, xiao-rp2040, esp32, samd11]
applies_to_tools: [kicad, python3]
lifecycle: draft
evidence: E1
created: 2026-12-05
last_reused: 2026-12-05
supersedes: []
---

# LSN-0012｜PCB 网络连通性与铣削公差

## 一句话经验

用脚本生成 PCB 时，**只查“焊盘是否悬空”会漏掉最危险的缺陷**：几何修饰（倒角、圆角、走线合并）或布局修改会静默断开网络（包括铺铜区与地/电源的连接），必须新增**网络连通图断言**（每条网络只有一个连通分量）并把“铺铜前清零未连接项”写入流程；同时间距门禁必须按**目标工艺**（铣板 ≥ 17 mil）而不是板厂能力取值。

## 来源与上下文

外部一手实录（Fab Academy 2024–2026 学员与实验室小组实测，**外部声明 E1，本地未复现**）：

- [RES-0012 KiCad 2 层板布局布线高频 Bug、铣削公差与返工](../../research/RES-0012-fabacademy-kicad-2layer-bugs-and-rework.md)
- 原子抽取：[extractions-2024.jsonl](../harvest/extractions-2024.jsonl)（`pcb-layout` 4 条）、[extractions-2025.jsonl](../harvest/extractions-2025.jsonl)（`pcb-layout` 14 条 + `process-data` 8 条）、[extractions-2026.jsonl](../harvest/extractions-2026.jsonl)（`pcb-layout` 8 条）
- 涉及学员（独立来源）：bangor/megan-round、barcelona/riichiro-yamamoto、kamplintfort/bianca-guimaraes（2024）；isafjordur/johannes-andresson、aalto/forrest-oliphant、benfica/daniel-osika、barcelona/mark-shamash、kochi/akash-edamana、moonlighter/victoria-gonzalez（2025）；barcelona/yara-thomas、aalto/tomi-nieminen、barcelona/gabriel-staceychartrand（2026）
- 本地相关经验：[LSN-0008 圆形结构化 PCB 与布局硬门禁](LSN-0008-circular-structural-pcb-and-layout-drc.md)（本卡是它的**第 6 项断言补充**，不替代）

## 预期与实际（外部学员观察）

- 预期：跑完 DRC、确认没有悬空焊盘，板子就是对的。
- 实际：
  - **同一网络多引脚只连一部分**：ESP32 三个 3.3 V 引脚只连上 1 个，整机不上电，只能飞线（yara-thomas）。
  - **布局修改静默破坏铺铜连接**：焊接时才发现地没有连到铺铜区，怀疑 XIAO 下方的铺铜根本不是地，“这个错误发生在某次用 KiCad 修改布局的过程中”（tomi-nieminen）。
  - **铺铜掩盖未连接项**：DRC 的第二个标签页 Unconnected items 被忽略，问题在铺铜之后才暴露（tomi-nieminen）；另有 5 条违规（电平转换器 pin 9 未接、两地未连铺铜）在导出时才被发现。
  - **网络标签只打一端** → 少两条走线，且改原理图会推翻已完成的布局（johannes-andresson）。
  - **走线间距等于刀径** → 铣后相邻走线短路，只能用钢尺 + 刀割铜修复（johannes-andresson）。
  - **同一网络被拆成互不连通的两块**（2024 届两例）：XIAO 的 GND 引脚没连到板上其余的地，只能用 0 Ω 电阻桥接或板后飞线（megan-round）；另一例上电读数异常，查走线才发现存在 2 块互不相连的地，用额外导线修复（riichiro-yamamoto）。
- 是数字结果还是实物结果：实物结果（不上电、短路、返工）+ 工艺数值（见下表）。

## 原始证据

| 事实 | 数值 | 来源 |
|---|---|---|
| 3 个 3.3 V 引脚只连 1 个 → 整机不上电，飞线修复 | 3 / 1 | [barcelona/yara-thomas week08](https://fabacademy.org/2026/labs/barcelona/students/yara-thomas/assignments/%208.%20Electronics%20Production/) |
| 复位上拉连接不可靠 → 反复重启、烧录失败 | — | 同上 |
| 布局修改后地未连到铺铜区 | — | [aalto/tomi-nieminen week07](https://fabacademy.org/2026/labs/aalto/students/tomi-nieminen/documentations/07-electronics-production.html) |
| 铺铜前必须清零 Unconnected items | — | [aalto/tomi-nieminen week06](https://fabacademy.org/2026/labs/aalto/students/tomi-nieminen/documentations/06-electronics-design.html) |
| 导出前 5 条违规（pin 9 未接 + 2 处地未连铺铜） | 5 | [aalto/tomi-nieminen week09](https://fabacademy.org/2026/labs/aalto/students/tomi-nieminen/documentations/09-output-devices.html) |
| 网络标签漏重复 → 少 2 条走线 | 2 | [isafjordur/johannes-andresson week06](https://fabacademy.org/2025/labs/isafjordur/students/johannes-andresson/assignments/week06/) |
| 5 V USB 与板载 5 V 轨漏连线 → 跳线 | — | [isafjordur/johannes-andresson week08](https://fabacademy.org/2025/labs/isafjordur/students/johannes-andresson/assignments/week08/) |
| 铺铜区报“not connected” | — | [aalto/forrest-oliphant week06](https://fabacademy.org/2025/labs/aalto/students/forrest-oliphant/fab-academy/06-electronics-design.html) |
| 走线间距 = 刀径 → 铣后短路 | 0.4 mm / 0.4 mm | [isafjordur/johannes-andresson week08](https://fabacademy.org/2025/labs/isafjordur/students/johannes-andresson/assignments/week08/) |
| 布线前用 ratsnest 确认未连接网络 | — | [barcelona/gabriel-staceychartrand week08](https://fabacademy.org/2026/labs/barcelona/students/gabriel-staceychartrand/assignments/week08.html) |
| Kochi 实测：最小间距 ≥ 17 mil、最小线宽 ≥ 10 mil | 17 mil / 10 mil | [kochi lab week08](https://fabacademy.org/2025/labs/kochi/group_assignments/Week_8_Group_Assignment/) |
| Ilmenau 实测：最细 0.254 mm、最小间距 0.1778 mm | 0.254 / 0.1778 mm | [ilmenau lab week08](https://fabacademy.org/2025/labs/ilmenau/assignments/week08/) |
| XIAO 的 GND 未连到其余 GND → 0 Ω 电阻桥接或板后飞线 | 0 Ω | [bangor/megan-round week08](https://fabacademy.org/2024/labs/bangor/students/megan-round/assignments/week08.html) |
| 电压读数异常 → 查出 2 块互不相连的 GND，额外飞线修复 | 2 | [barcelona/riichiro-yamamoto week11](https://fabacademy.org/2024/labs/barcelona/students/riichiro-yamamoto/01_Task/Week11_Input/W11_Documentation.html) |
| 步进驱动 MS 引脚各接 10 kΩ 到地，避免引脚悬空 | 10 kΩ | [barcelona/riichiro-yamamoto week11](https://fabacademy.org/2024/labs/barcelona/students/riichiro-yamamoto/01_Task/Week11_Input/W11_Documentation.html) |
| 按 air-wires 逐条布线直到无孤岛，再加地平面 | — | [kamplintfort/bianca-guimaraes week04](https://fabacademy.org/2024/labs/kamplintfort/students/bianca-guimaraes/assignments/04-electronics-production.html) |

## 根因与替代解释

- 已确认根因：①“焊盘悬空”类检查只看焊盘，不看**网络拓扑**，因此多引脚网络只连一部分、铺铜区未连、走线端点指向已被删除的顶点都不会被报出；②几何修饰与布局修改会改变拓扑却缺少复检；③铺铜会掩盖未连接状态；④间距门禁按板厂能力而非实际铣削能力取值。
- 未排除的解释：个别学员的断线也可能叠加了 Gerber 导出或铣削对位误差；外部记录未逐项分离。
- **跨届交叉验证结果（2024–2026）**：「同一网络被拆成互不连通的多块」这一缺陷类别已由三届、至少 6 位独立学员复现——2024 megan-round（XIAO GND 未连）、2024 riichiro-yamamoto（2 块 GND）、2026 yara-thomas（3 个 3.3 V 只连 1 个）、2026 tomi-nieminen（地未连铺铜 + 布局修改静默断开）、2025 johannes-andresson（网络标签漏重复少 2 条走线 / 5 V 轨漏连）、2024 bianca-guimaraes（按 air-wires 布线到无孤岛，作为正向做法）。三届均靠**事后飞线/跳线**修复，无一例在制造前被自动检查拦住，说明“网络连通图断言”确属缺失环节。
- 「引脚悬空需 10 kΩ 确定电平」同样三届复现：2024 riichiro-yamamoto（MS 引脚下拉）、2025 johannes-andresson（按键无下拉变触摸键）、2026 官方/学员口径（上拉/下拉参考 10 kΩ）。

## 修复与复测

- 外部学员的修复：飞线/跳线、割铜修复、铺铜前清零未连接项、ratsnest 复核、间距加大、封装按本地能力修订。
- **本地复测：尚未进行**（本卡为 E1 外部声明）。本仓库 `generate_pcb.py` 需新增第 6 项断言（见下），返工后回写。

## 可复用规则

1. **新增第 6 项硬断言：网络连通图**
   - 对每条网络建图（节点 = 焊盘/过孔/走线端点，边 = 走线段与铺铜连接），断言 `连通分量数 == 1`。
   - 走线端点必须落在**当前几何**的顶点上；几何修饰（倒角/圆角/合并）后必须**重新解析顶点引用**并重跑断言。
   - 铺铜区必须显式验证与目标网络连通。
   - 悬空焊盘必须**显式白名单并写明理由**，不得整体忽略 DRC。
2. **流程**：铺铜（Fill Zones）之前清零 Unconnected items；导出制造文件前违规数清零并逐条解释。
3. **间距按目标工艺取值**：铣板参考 ≥ 17 mil（Kochi）/ 0.2 mm 间距（Ilmenau）；不得只按板厂 6/6 mil。
4. **电源与输入**：多电源路径逐条核对连通；存在反向灌电路径时串二极管；机械按键/限位开关必须上拉或下拉（参考 10 kΩ）。
5. **封装与线宽**：封装选型对照本地最小可加工间距（必要时外移焊盘）；线宽在 EDA 里显式设定；同封装必须逐针核对 pinout。
6. **引脚映射**：原理图与固件 pin 定义逐条对照（引脚映射表双端驱动）。
7. **验证顺序**：电源分配 → 通断检查 → 烧录 → 逐个外设（yara-thomas）。

## 适用与不适用条件

- 适用：脚本生成 PCB（KiCad / Code-EDA）、实验室铣板、2 层结构化 PCB。
- 不适用：多层板或全自动布线且有完整 ERC/DRC 闭环的商业流程（但“网络连通图”思想仍适用）。
- 数值边界：17 mil / 0.2 mm 为铣板经验值，换刀具、材料或设备必须重新特征化；板厂投板时按板厂规则取值。

## 反模式

- **只查焊盘悬空**：漏掉多引脚部分连接、铺铜未连、端点指向旧顶点（本项目 +3V3 T 型断线即属此类）。
- **铺铜后再看未连接项**：问题被铜皮掩盖。
- **间距 = 刀径**：导出与刀具公差叠加即短路。
- **整体忽略 DRC 未连接项**：把真断线当误报。
- **同封装不同 pinout 直接替换**。

## 资产更新

- 技能卡：回写 `FA-05`（电路与 EDA）——新增“网络连通图 DRC”检查项与指向 RES-0012/LSN-0012。
- 模板／检查表：建议在 `templates/` 增加“PCB 连通性与工艺检查表”。
- Genome／生成器：`generate_pcb.py` 增加网络连通图断言（本项目当前 5 项断言不足）。
- 研究队列：无。
- 教学或人类最低能力清单：读懂 ratsnest / Unconnected items 并逐条裁定，应列入 EDA 最低能力。

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-05 | 首次建卡（外部来源聚合） | — | — | — |

至少一次跨任务复用并记录后，才考虑从 `draft` 晋级为 `validated_pattern`；本卡当前无本地证据，不得升级为 E2/E3。

## 失效与替代

- 何时失效：改用带完整连通性检查的 EDA 流程（如 KiCad 的 ratsnest + DRC 全绿并纳入 CI）后，手工核对部分可退化；但**脚本生成的几何修饰**仍必须自建连通图断言。
- 替代关系：本卡补充（不替代）[LSN-0008](LSN-0008-circular-structural-pcb-and-layout-drc.md)；电气类问题与 [LSN-0011](LSN-0011-harness-connectors-and-serviceability.md) 的线束规则互补。
