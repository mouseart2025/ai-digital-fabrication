---
id: RES-0012
title: Fab Academy 学员实录｜KiCad 2 层板布局布线高频 Bug、铣削公差与返工（2024–2025）
type: case
url: https://fabacademy.org/2025/nueval/electronics_design.html
owner: 冯磊
source_id: SRC-FAB-STUDENT-SITES
skills: [FA-05, FA-07, FA-03]
projects: [01-fab-genome]
lifecycle: distilled
maturity: M1
evidence: E1
published: 2025-07-11
retrieved: 2026-12-05
last_verified: 2026-12-05
---

# RES-0012｜Fab Academy 学员实录：2 层板布局布线高频 Bug、铣削公差与返工

## 核心问题

本项目（机械含羞草 / Fab Genome）PCB 生成器已通过 5 项硬断言（0 同层短路、0 悬空焊盘、0 Courtyard 重叠、0 90° 直角、全铜皮距板边 ≥ 0.8 mm），但仍然出现**肉眼可见的断线**：`+3V3` 拐角做 45° 倒角时删掉了原直角顶点 `(51.5, 22.5)`，而分支走线的起点仍留在旧顶点上，形成 T 型节点断线。

**根因**：现有 DRC 只查“焊盘是否悬空”，**不查网络连通图**——几何修饰（倒角、圆角、打断）改变了走线拓扑，却没有断言“每条网络的实际连通性”。本卡汇总 Fab Academy 学员在同类问题上的真实踩坑与返工记录，并给出可执行的 DRC 升级清单。

## 数据源与筛选口径

- 原子抽取：[knowledge/harvest/extractions-2025.jsonl](../knowledge/harvest/extractions-2025.jsonl)（`domain = pcb-layout` 14 条 + `process-data` 8 条）。
- 2024 届补充（跨届交叉验证）：[knowledge/harvest/extractions-2024.jsonl](../knowledge/harvest/extractions-2024.jsonl)（`domain = pcb-layout` 4 条：XIAO GND 未连、2 块互不相连的 GND、MS 引脚 10 kΩ 防悬空、按 air-wires 布线到无孤岛）。
- 抓取与快筛：[scripts/fa_harvest.py](../scripts/fa_harvest.py)、[knowledge/harvest/manifest-2025.jsonl](../knowledge/harvest/manifest-2025.jsonl)（190 人；101 人快筛 ≥ 6 分）。
- 实验室小组实测页：[labs-2025 抓取结果](../knowledge/harvest/README.md)（268 页全部成功）。
- 全部为**外部一手实录**，本地未复现，故 `evidence: E1`。

## 一、连通性类 Bug（与本项目 T 型断线同源）

### 1.1 网络标签只打一端 → 少两条走线，且会推翻已完成的布局

> "I forgot to repeat the labels for UART RX and TX at the microcontroller side so there are two traces missing! ... this changes would ruin my nice PCB layout."
> — [isafjordur/johannes-andresson, 2025, week06](https://fabacademy.org/2025/labs/isafjordur/students/johannes-andresson/assignments/week06/)

**规则**：网络标签必须**成对出现**；原理图改动会推翻布局，因此必须在**布局之前**用 ERC/网络连通检查确认每条网络两端都已命名。

### 1.2 多电源路径漏连线 → 只能飞线补救

> "I discovered one more issue, which was a connection missing between the 5 V USB power and the 5 V circuit on the board, because it can be either powered by 12 V or USB. I solved that using a jumper wire."
> — [isafjordur/johannes-andresson, 2025, week08](https://fabacademy.org/2025/labs/isafjordur/students/johannes-andresson/assignments/week08/)

**规则**：多电源路径必须逐条核对“电源 → 负载”连通性；跳线只是补救，必须同时进 BOM 与装配说明。

### 1.3 铺铜区与网络未真正连通（DRC 直接报出）

> "Design Rules Checker showing that the filled zone for power ground is not connected. ... I didn't manage to get one pin connected with a front trace, so I made through-holes with the intention of adding a jumper wire"
> — [aalto/forrest-oliphant, 2025, week06](https://fabacademy.org/2025/labs/aalto/students/forrest-oliphant/fab-academy/06-electronics-design.html)

**规则**：铺铜后必须重跑 DRC 并确认**铺铜区与目标网络连通**；正面布不通时用通孔 + 跳线，但要记录。

### 1.4 “未连接焊盘”必须逐条裁定，不能整体忽略

> "the software detects an unconnected GROUND PAD and marks it as an error. In my design, that's intentional—I'm not planning to connect this pad to anything, and that's perfectly acceptable (not every pad has to be connected)."
> — [benfica/daniel-osika, 2025, week06](https://fabacademy.org/2025/labs/benfica/students/daniel-osika/WEEK06/)

**规则**：DRC 的悬空项要**逐条判定并写明原因**；既不能整体忽略 DRC，也不能把真断线当误报。**这正是本项目的缺口**：只查“焊盘悬空”而不查“网络连通”，等于把判定责任交给肉眼。

### 1.5 引脚映射错误到联网周才暴露

> "UPDATE: In the week of Embedded Networking I discovered that my SCL and SDA are connected to the wrong pins."
> — [benfica/daniel-osika, 2025, week10](https://fabacademy.org/2025/labs/benfica/students/daniel-osika/WEEK10/)

**规则**：外设总线引脚必须在原理图阶段与固件 pin 定义**逐条对照**；用一张引脚映射表同时驱动原理图与代码。

### 1.6 同封装 ≠ 同引脚

> "the voltage regulator I used in the schematic was from the list of the Fab Inventory (NCV1117ST50T3G) and the one I used was marked \"5V 1A voltage regulator\" and had the same footprint, but was a different type and had not the same pinout!"
> — [isafjordur/johannes-andresson, 2025, week12](https://fabacademy.org/2025/labs/isafjordur/students/johannes-andresson/assignments/week12/)

**规则**：替换器件必须逐针核对型号数据手册的引脚定义，重做引脚映射。

### 1.7 本仓库对应教训（本地观察，非外部声明）

几何修饰（45° 倒角、圆角、走线合并）会**改变走线拓扑**：删掉直角顶点后，分支走线的起点若仍指向旧顶点，就形成肉眼可见的 T 型断线，而“焊盘是否悬空”类检查完全发现不了。

→ 必须新增**网络连通图断言**（见 §5.1），这是本卡最重要的转化产物。

## 二、电气类 Bug（板子能上电，但行为错误）

| 现象 | 根因 | 修复 | 来源 |
|---|---|---|---|
| 插 USB 时 5 V 稳压器严重发热，电流 250 mA | 5 V 从 USB 反向灌入稳压器输出端 | 在稳压器输出端串 0.5 W 二极管 | [isafjordur/johannes-andresson, 2025, week08](https://fabacademy.org/2025/labs/isafjordur/students/johannes-andresson/assignments/week08/) |
| 按键手指靠近即触发（变成“触摸键”） | 数字输入无上拉/下拉，引脚状态由噪声决定 | 加 10 kΩ 下拉（或启用内部上拉并明确极性） | 同上 |

**规则**：存在反向灌电路径的电源轨必须串二极管或用电源路径芯片；**任何机械按键 / 限位开关接入数字输入必须配置上拉或下拉**（这一点同时适用于本项目的限位开关电路）。

## 三、DFM / 铣削类 Bug

### 3.1 走线间距等于刀径 → 铣后短路

> "There are some traces connected to each other, where they shouldn't be connected. That might be caused by some tolerance issue from exporting the traces and the spacing between the traces set to the same width as the end mill."
> — [isafjordur/johannes-andresson, 2025, week08](https://fabacademy.org/2025/labs/isafjordur/students/johannes-andresson/assignments/week08/)（用钢尺 + 美工刀割铜修复；工艺参数：1/64″ 0.4 mm 铣走线、1/32″ 0.8 mm 铣外形、外形外扩 0.8 mm、4 mm/s、走线切深 0.1 mm）

**规则**：走线间距必须**显著大于**刀具直径（本例间距 = 刀径 = 0.4 mm 即出事），并在生成刀路后复核。

### 3.2 封装小到铣不出来 → 改封装

> "It comes in a TI package named DBV which is too small for milling with the standard tool ... I moved the pads 0,05 mm away from each other so the space in between them is 0,4 mm."
> — [isafjordur/johannes-andresson, 2025, week06](https://fabacademy.org/2025/labs/isafjordur/students/johannes-andresson/assignments/week06/)

**规则**：封装选型必须先对照本地最小可加工间距；必要时在封装编辑器里外移焊盘（本例 0.05 mm → 间隙 0.4 mm）。

### 3.3 线宽是设计参数，不是制造参数

> "I didn't realize the stroke weight of the trace lines are set in KiCad and not in the milling software. The default stroke is too thin even for a 1/64 tool bit."
> — [moonlighter/victoria-gonzalez, 2025, week8](https://fabacademy.org/2025/labs/moonlighter/students/victoria-gonzalez/assignments/week8.html)

**规则**：线宽必须在 **EDA 里按刀具能力显式设定**，不能依赖铣削软件默认值。

### 3.4 双面板对位与起皮

> "I had faced an issue of the tracks peeling off then i hade to mill again and then accidentally wile placing the board for second side I placed the board on the orientation so i Had to mill again"
> — [kochi/akash-edamana, 2025, week9](https://fabacademy.org/2025/labs/kochi/students/akash-edamana/Template/Week_9.html)

**规则**：双面板必须有固定对位基准（定位孔/销）并记录第二面装夹方向；起皮说明切深/进给过大或铜箔附着不良。

### 3.5 去焊桥的机械损伤

> "I made a bridge from the tab to the ground. I tried to remove it with copper braid, but I ended up pulling up the traces."
> — [aalto/forrest-oliphant, 2025, week08](https://fabacademy.org/2025/labs/aalto/students/forrest-oliphant/fab-academy/08-electronics-production.html)

**规则**：去焊桥优先用刀片切开，薄走线区域避免用吸铜线硬吸。

## 四、实验室小组实测公差表（可直接进技能卡）

| 实验室 | 设备 / 刀具 | 最小线宽 | 最小间距 | 设计规则 / 备注 | 来源 |
|---|---|---|---|---|---|
| Kochi (2025) | 0.4 mm 平底 / 0.8 mm 外形 / 0.2 mm 60° V / 0.1 mm 20° V | ≥ 10 mil (0.254 mm) | **≥ 17 mil (0.43 mm)** | 0.6 mm 铆钉需 0.85 mm 孔；1 mm 铆钉需 1.45 mm 孔 | [week08 group](https://fabacademy.org/2025/labs/kochi/group_assignments/Week_8_Group_Assignment/) |
| Ilmenau (2025) | Carvera：0.2 mm V 刀走线 + 0.8 mm 立铣刀外形 | 0.254 mm | 0.1778 mm | 间距 0.2 mm；距板边与大铜面 0.3 mm；线宽 0.26–2.54 mm（常用 0.4 mm） | [week08 group](https://fabacademy.org/2025/labs/ilmenau/assignments/week08/) |
| Westharima (2025) | Roland MDX-40：0.4 mm 刀、切深 0.15 mm（最大 0.3 mm）、2.5 mm/s | 电源 0.8 mm / 信号 0.4 mm | 0.4 mm 刀无法做 < 0.4 mm 间隙 | 板厂参考 6/6 mil、1 oz Cu | [week08 group](https://fabacademy.org/2025/labs/westharima/week08/) |
| Singapore (2025) | 0.1 mm V 刀 | — | 切深 0.4 mm → 细节下限 0.016 mm；切深 0.3 mm → 0.013 mm 但留残铜 | 切深在“分辨率”与“残铜”间取舍 | [week08 group](https://fabacademy.org/2025/labs/singapore/group.assignments/wk08_group.html) |

**共同结论**：铣板工艺下**最小间距是最脆弱的约束**（Kochi 要求 ≥ 17 mil），远严于板厂 6/6 mil；本仓库生成器的间距门禁应按**目标工艺**而非板厂能力取值。

### 4.1 切割工艺实测（同属 DFM，供参考）

| 实验室 | 材料 / 参数 | 关键数值 | 来源 |
|---|---|---|---|
| Ilmenau | 3 mm HDF，90% 功率 / 18 mm/s | kerf 0.1 mm；槽 2.5 mm 最佳、2.6 mm 偏松 | [week03 group](https://fabacademy.org/2025/labs/ilmenau/assignments/week03/) |
| Kamplintfort | 3 mm HDF | 100 mm → 实测 99.02 mm（总 kerf 0.97 mm，单边 0.044 mm）；柔性铰链间隙恒定 0.39 mm | [group page](https://fabacademy.org/2025/labs/kamplintfort/computer_controlled_cutting.html) |
| Bhutan | 5 mm 纸板 | 4.8 mm 最佳配合；标称 5.4 mm 槽实测 5.65 mm | [week03 group](https://fabacademy.org/2025/labs/bhutan/assignments/week03/) |
| Singapore | 3.37 mm 胶合板 | CAD 按 3.15 mm 才紧配；3.10 mm 插不进、3.30 mm 偏松 | [week03 group](https://fabacademy.org/2025/labs/singapore/group.assignments/wk03_group.html) |

## 五、转化为本仓库的可执行规则

### 5.1 新增第 6 项硬断言：网络连通图（最高优先级）

在 PCB 生成器中，对**每条网络**建立连通图（节点 = 焊盘 / 过孔 / 走线端点，边 = 走线段与铺铜连接），断言：

1. `network_components(net) == 1`（每条网络只有一个连通分量）——直接捕获本项目的 T 型断线；
2. 走线端点必须落在**当前几何**的顶点上（几何修饰后重新解析顶点，禁止引用旧坐标）；
3. 45° 倒角 / 圆角等**拓扑修饰**必须在修饰后重新生成端点引用，并重跑连通性断言；
4. 悬空焊盘必须**显式白名单**（写明理由），不得整体忽略。

### 5.2 其他应补入生成器 / 复核清单的项

| 类别 | 规则 |
|---|---|
| 几何 | 倒角/圆角/合并后必须重算端点引用并重跑连通性（见 5.1） |
| 间距 | 间距门禁按**目标工艺**取值（铣板参考 ≥ 0.43 mm / Kochi 17 mil），不得只按板厂 6/6 mil |
| 电源 | 多电源路径逐条核对连通；反向灌电路径串二极管；电源线加宽（数据线 ≥ 0.2 mm、建议 0.3–0.4 mm，电源更宽） |
| 输入 | 机械按键 / 限位开关必须上拉或下拉（参考 10 kΩ） |
| 封装 | 封装选型对照本地最小可加工间距；替换器件逐针核对 pinout |
| 引脚 | 原理图与固件 pin 定义逐条对照（引脚映射表双端驱动） |
| 制造 | 线宽在 EDA 里显式设定；双面板固定对位基准并记录装夹方向 |
| 文档 | 跳线 / 飞线必须进 BOM 与装配说明；DRC 悬空项逐条裁定并写明原因 |

## 六、证据边界

- 全部为**外部一手实录**（学员自述 + 实验室小组实测），本地未复现，标 `E1`；不得据此把任何技能卡升级为 `E2/E3`。
- 各实验室数值受其设备、刀具磨损、材料批次与测量方式影响，跨实验室不可直接相加；引用时必须带实验室与年份。
- 本仓库的 T 型断线属**本地观察**（生成器代码事实），与外部声明分开记录。
- **2024 届交叉验证（已落盘）**：「同一网络被拆成互不连通的多块」在三届、至少 6 位独立学员处复现（2024 megan-round 的 XIAO GND 未连、2024 riichiro-yamamoto 的 2 块 GND、2026 yara-thomas 的 3 个 3.3 V 只连 1 个、2026 tomi-nieminen 的地未连铺铜、2025 johannes-andresson 的标签漏重复与 5 V 轨漏连），且三届均只能事后飞线/跳线修复，无一例在制造前被自动检查拦住——这构成新增“网络连通图断言”的直接外部依据；正向做法见 2024 bianca-guimaraes（按 air-wires 布线至无孤岛）。

## 七、原始 URL 清单

| 学员 / 来源 | URL |
|---|---|
| isafjordur / johannes-andresson (2025) week06 | https://fabacademy.org/2025/labs/isafjordur/students/johannes-andresson/assignments/week06/ |
| isafjordur / johannes-andresson (2025) week08 | https://fabacademy.org/2025/labs/isafjordur/students/johannes-andresson/assignments/week08/ |
| isafjordur / johannes-andresson (2025) week12 | https://fabacademy.org/2025/labs/isafjordur/students/johannes-andresson/assignments/week12/ |
| aalto / forrest-oliphant (2025) week06 | https://fabacademy.org/2025/labs/aalto/students/forrest-oliphant/fab-academy/06-electronics-design.html |
| aalto / forrest-oliphant (2025) week08 | https://fabacademy.org/2025/labs/aalto/students/forrest-oliphant/fab-academy/08-electronics-production.html |
| benfica / daniel-osika (2025) week06 | https://fabacademy.org/2025/labs/benfica/students/daniel-osika/WEEK06/ |
| benfica / daniel-osika (2025) week10 | https://fabacademy.org/2025/labs/benfica/students/daniel-osika/WEEK10/ |
| barcelona / mark-shamash (2025) week06 | https://fabacademy.org/2025/labs/barcelona/students/mark-shamash/assignments/week06.html |
| kochi / akash-edamana (2025) week9 | https://fabacademy.org/2025/labs/kochi/students/akash-edamana/Template/Week_9.html |
| moonlighter / victoria-gonzalez (2025) week8 | https://fabacademy.org/2025/labs/moonlighter/students/victoria-gonzalez/assignments/week8.html |
| kochi lab week08 group | https://fabacademy.org/2025/labs/kochi/group_assignments/Week_8_Group_Assignment/ |
| ilmenau lab week08 group | https://fabacademy.org/2025/labs/ilmenau/assignments/week08/ |
| westharima lab week08 group | https://fabacademy.org/2025/labs/westharima/week08/ |
| singapore lab week08 group | https://fabacademy.org/2025/labs/singapore/group.assignments/wk08_group.html |
| ilmenau lab week03 group | https://fabacademy.org/2025/labs/ilmenau/assignments/week03/ |
| kamplintfort lab cutting group | https://fabacademy.org/2025/labs/kamplintfort/computer_controlled_cutting.html |
| bhutan lab week03 group | https://fabacademy.org/2025/labs/bhutan/assignments/week03/ |
| singapore lab week03 group | https://fabacademy.org/2025/labs/singapore/group.assignments/wk03_group.html |
| 官方评估标准 (2025) | https://fabacademy.org/2025/nueval/electronics_design.html |
