---
id: RES-0011
title: Fab Academy 学员实录｜系统集成：传感器视窗、限位安装与线束（2024–2025）
type: case
url: https://fabacademy.org/2025/nueval/system_integration.html
owner: 冯磊
source_id: SRC-FAB-STUDENT-SITES
skills: [FA-14, FA-11, FA-08, FA-01, FA-07]
projects: [01-fab-genome]
lifecycle: distilled
maturity: M1
evidence: E1
published: 2025-07-11
retrieved: 2026-12-05
last_verified: 2026-12-05
---

# RES-0011｜Fab Academy 学员实录：系统集成（传感器视窗、限位安装与线束）

## 核心问题

本项目（机械含羞草 / Fab Genome）在系统集成阶段暴露三类问题，本卡用 Fab Academy 学员的一手实录回答：

1. **限位开关**：开关本体与触发件超出结构包络（升到 Y=56.5 mm 超出立柱顶面 Y=56 mm）、线从立柱顶穿出——真实工程里限位是怎么定位、怎么留余量、怎么防过冲的？
2. **前端光感 / ToF 窗口**：目前只是一块黑片浮贴在曲面陶壳上，没有沉台、挡光环与内侧固定——真实工程里光敏窗口怎么做？
3. **线束与接线表达**：过线图偏软件框图——真实工程里线束怎么分级、怎么留可维护性？

## 数据源与筛选口径（可复现）

- 抓取脚本：[scripts/fa_harvest.py](../scripts/fa_harvest.py)（`manifest` → `probe` → `scan` → `triage` → `snippets`）。
- 队列与打分：[knowledge/harvest/manifest-2025.jsonl](../knowledge/harvest/manifest-2025.jsonl)、[probe-2025.jsonl](../knowledge/harvest/probe-2025.jsonl)（2025 届 190 人全部 HTTP 200；关键周页面 895/910 抓取成功）。
- 原子抽取：[knowledge/harvest/extractions-2025.jsonl](../knowledge/harvest/extractions-2025.jsonl)（47 条，覆盖 39 个一手 URL；本卡引用其中 21 条）。
- 2024 届补充（跨届交叉验证）：[knowledge/harvest/extractions-2024.jsonl](../knowledge/harvest/extractions-2024.jsonl)（9 条 / 7 个一手 URL / 7 位学员，覆盖限位安装 2 条、视窗 1 条、线束 2 条、PCB 连通性 4 条）。
- **重要修正**：外部建议中“优先读 GitLab 原始源码”的捷径**不成立**——`gitlab.fabcloud.org/academany/fabacademy/<YEAR>` 年份组公开项目几乎为空（2025/2026/2024/2018 组 API 返回 0 个项目，2021 组仅 1 个），学员站点才是可读的一手来源。
- 全部内容为**外部声明**（学员一手实录），本地未复现，故 `evidence: E1`。

## 一、限位开关与回零包络

### 1.1 行程必须与结构包络逐毫米比对，超出就用机械方式缩短

> "The purchased actuator had a 100 mm stroke, which exceeded the travel needed to go from horizontal to vertical. Rather than adding external limit switches (which would consume extra pins on the microcontroller), I reduced the stroke by inserting a 3D-printed part that activated the internal limit switches."
> — [leon/david-fernandez, 2025, week16](https://fabacademy.org/2025/labs/leon/students/david-fernandez/assignments/week16.html)

**规则**：执行器/开关的**全行程包络**（本体 + 触发件 + 线缆弯曲半径）必须落在结构可用空间内；超出时优先用机械限位块触发**内置**限位，而不是把外置开关硬塞进包络外。

### 1.2 极限位置要做受力校核，否则“能到位”会变成“会拉断”

> "retracting the actuator did not tilt the panel back down because the linkage angle was too shallow, producing mostly axial load. This pulled on the panel lugs and broke this part and one hinge. The fix was to limit maximum tilt to around 70° ... The rod-end bracket was also redesigned with thicker lugs and larger fillets."
> — 同上

**规则**：限位触发点不能只按“行程末端”设定，必须校核**极限位置处的连杆受力方向**；接近死点时把上限收小（本例 70°），受拉耳片加厚 + 加大圆角。

### 1.3 限位开关是回零参考，不是硬止挡

> "it goes home it goes to the limit switch and clicks it then move away 1CM away from it ... when we go backwards for a distance more than it should the stepper motor continues to move even if it hit the limit switch so we need to limit this"
> — [egypt/doaa-elbess, 2025, week12](https://fabacademy.org/2025/labs/egypt/students/doaa-elbess/assignments/Week12/week12.html)（`homingOffset = 10 mm`）

**规则**：回零触发后必须**回退固定量**（该组 10 mm），并对回零方向设**软件行程上限**；否则一次指令错误就会把运动件顶进结构。

### 1.4 触发点应略早于机械硬限位，且安装位置要可微调

> "The heigth was adjusted by turning the Leadscrew until the Z-Carriage nearly hits flex-coupler. The Switch Holder was screwed at the point, where the limit Switch was pressed."
> — [kamplintfort/mikanils-gunther, 2025, week12](https://fabacademy.org/2025/labs/kamplintfort/students/mikanils-gunther/assignments/week12.html)

> "Adding end stops to the X- and Y-axes was straightforward, as I was able to design a single mounting plate that could be directly attached to the frame ... the position of the end stops can be easily adjusted."
> — [ilmenau/benedikt-feit, 2025, week12](https://fabacademy.org/2025/labs/ilmenau/students/benedikt-feit/week12/)（同页记录 Z 轴限位装在随动静件上“略不稳但可用”）

**规则**：开关装在**固定结构侧**、触发件装在**运动侧**；先把运动件手动转到“几乎碰到机械极限”，再把开关座固定在刚好触发处；安装板要留**可调余量**（长圆孔或可滑移）。

### 1.5 开关座必须先实测再建，且要给紧固件留空间

> "I assembled the limit switch using zip tie but I guess next time if I redesigned this I will pay more attention to where I put the limit switch and make sure the screws have place to go."
> — [egypt/doaa-elbess, 2025, week12](https://fabacademy.org/2025/labs/egypt/students/doaa-elbess/assignments/Week12/week12.html)（同页：找不到同尺寸 3D 模型，用卡尺实测后建模；用 T 型螺母固定到机架）

**规则**：无原厂模型时**卡尺实测**再建；开关座必须显式留出螺丝与工具可达空间（扎带固定属反模式）。

### 1.6 可引用的回零参数基线

| 参数 | 数值 | 来源 |
|---|---|---|
| 回零进给 / 寻零速度 | 500 mm/min / 8000 mm/min | [kochi/ashish-joy, 2025, week12](https://fabacademy.org/2025/labs/kochi/students/ashish-joy/assignments/week12.html)（Grbl 默认） |
| 防抖 / 回零后回退 | 250 ms / 3.0 mm | 同上 |
| 硬限位 / 软限位 | 默认关闭 / 默认关闭 | 同上（桌面机需自行启用软限位） |
| 无开关时的替代 | 步数上限 X=800、Y=1000（**反模式**） | [puebla/leonardo-zamora, 2025, week12](https://fabacademy.org/2025/labs/puebla/students/leonardo-zamora/assignments/week12/week12.html) |

## 二、光感 / ToF 窗口与漏光

### 2.1 窗口不是贴片：挡光隔墙 + 透明罩 + 壳体止口

> "A phototransistor sensor array with baffles provides directional light sensing for tracking. The PCB is circular with four phototransistors ... A 3D-printed enclosure with four internal baffles protects the PCB and wiring ... The sensor module is covered by a vacuum‑formed clear PVC cap that admits light while protecting against rain splash."
> — [leon/david-fernandez, 2025, week16](https://fabacademy.org/2025/labs/leon/students/david-fernandez/assignments/week16.html)

**规则**：多光敏器件阵列必须**逐器件加内部挡光隔墙（baffle）**限定视场；窗口用**透明罩**（该例真空成型透明 PVC）而不是把器件裸露或贴黑片；壳体同时保护 PCB 与线束。

### 2.2 分体壳的接缝会漏光，必须设计止口

> "This week I added a seam to the enclosure for a cleaner finish and to prevent light leakage between the printed parts."
> — [bottrop/annasophia-brokuf, 2025, week16](https://fabacademy.org/2025/labs/bottrop/students/annasophia-brokuf/assignments/16/)

**规则**：光敏项目的分体壳必须做**止口 / 接缝（seam / rabbet）**阻断漏光，不能靠两片平面贴合。

### 2.3 环境光是一等设计约束（红外与 ToF 都会被污染）

> "The IR LEDs read based on the lighing ... if you bring it outsie, the sunlight can contain the infrare radiation triggering the sensors ... Sudden changes in ambient light can temporarily overwhelm the sensors"
> — [charlotte/elle-hahn, 2025, week16](https://fabacademy.org/2025/labs/charlotte/students/elle-hahn/assignments/week16/)

> "the vl53l7cx was really inaccurate, especially when in ambient lighting involving sunlight, which is a pain point for all of STM's time of flight sensor"
> — [charlotte/noah-smith, 2025, week9](https://fabacademy.org/2025/labs/charlotte/students/noah-smith/weeks/week9/week9.html)

> "the measurements were accurate to within 5mm for most surfaces ... The laser wavelength is 940nm infrared. Which should not be affected by indoor lighting but is affected by sunlight."
> — [reykjavik/magnus-petursson, 2025, week10](https://fabacademy.org/2025/labs/reykjavik/students/magnus-petursson/assignments/week10/)（VL53L1X 实测；该学员最终放弃把 ToF 当非接触限位）

**规则**：光敏/ToF 窗口设计必须写明**环境光假设**（室内/日光/灯位），结构上做遮挡与视场限定，固件上做阈值与去抖，并记录误判率。

### 2.4 窗口材料的透光/遮光属性要选对

> "Below i have shown the smoked acrylic that i have used as part of my display . its smoked so it is not opaque and is visible with a good looking effect"
> — [kochi/abin-mathew, 2025, final project](https://fabacademy.org/2025/labs/kochi/students/abin-mathew/projects/final-project/)

**规则**：烟色亚克力是**半透**材料，可做显示窗口但**不能当遮光件**；遮光要靠不透明隔墙 + 止口。

## 三、线束、接插件与可维护性

### 3.1 悬空导线 = 迟早断线；子组件之间必须可插拔

> "Transporting the machine today I managed to snap one of the cables for the top endstop ... If I had connectors between each component instead of dangling cables I wouldn’t have that issue."
> — [reykjavik/magnus-petursson, 2025, week16](https://fabacademy.org/2025/labs/reykjavik/students/magnus-petursson/assignments/week16/)（4 组线进 PCB 盒；提出改用 JST）

**规则**：每个可拆分子组件之间必须用**接插件**断开；模块化包装的前提是线束也能模块化断开。

### 3.2 压接要用工具，应力释放要靠结构

> "If I fail to properly pierce the cables, it might result in unstable connections, and may cause issues that are hard to debug. There is also a special connector crimping tool for that"
> — [aalto/sara-kutkova, 2024, week16](https://fabacademy.org/2024/labs/aalto/students/sara-kutkova/documentation/week16/)（导师 Neil 评审意见；同页：优先选带内置应力释放的器件或用螺钉固定）

**规则**：线束必须用**专用压接工具**；压接不良表现为“偶发、难复现”，必须靠工艺而非运气；应力释放优先用器件自带或螺钉固定。

### 3.3 走线路径 + 可插拔 = 可排查

> "The cables should be provided routing paths so that it is properly organized and the cables should be provided with proper connectors which can be easily disconnected and connected so that it would be easy to trouble shoot and debug."
> — [kochi/akash-edamana, 2025, week15](https://fabacademy.org/2025/labs/kochi/students/akash-edamana/Template/Week_15.html)

### 3.4 分级线束与可维护性（户外级案例）

> "Terminal blocks for off-the-shelf modules and the power PCB. Spade terminals for battery connections. Jumper wires to board headers ... Harnessing with heat-shrink, braided sleeve, and adhesive cable clips for routing. ... Serviceability is achieved by removing three outer panels to expose the electronics and connectors."
> — [leon/david-fernandez, 2025, week16](https://fabacademy.org/2025/labs/leon/students/david-fernandez/assignments/week16.html)

**规则**：功率线用端子排/叉形端子，板间用跳线到排针；统一热缩管 + 编织套管 + 线夹；可维护性用“**拆下 N 块外板即可接触全部电子件与接插件**”来定义（本例 N=3）。

### 3.5 PCB 要能被取出以接触接插件

> "The PCB is mounted by inserting it into slots in the housing. It is hold down by gravity, because it is required to remove it easily by hand to access the connectors on the back side. The wire routing is something I have to give a closer look."
> — [isafjordur/johannes-andresson, 2025, week16](https://fabacademy.org/2025/labs/isafjordur/students/johannes-andresson/assignments/week16/)

**规则**：接插件在背面时，PCB 应可**免工具取出**（插槽 + 重力压住）；同时把壳内线束固定到壳壁（该学员此版未做，自评为待改进）。

### 3.6 官方对“包装”的定义（评估标准）

> "What does \"implemented methods of packaging\" mean? Answer: PCB's are mounted, wires are soldered or connected with proper headers and/or connectors and neatly laid out and every part has it's dedicated place"
> — [Fab Academy 2025 评估标准 · System Integration](https://fabacademy.org/2025/nueval/system_integration.html)

> "My final projects electronics is a tangle of wires but it works. Is this sufficient? Answer: No. ... That includes arranging the wiring, use of connectors, etc."
> — [Fab Academy 2025 评估标准 · Final Project Requirements](https://fabacademy.org/2025/nueval/project_requirements.html)

## 四、转化为本仓库的可执行规则

### 4.1 限位开关（直接对应本项目 Y=56.5 > 56 的缺陷）

1. **包络断言**：在 STL/参数生成器里加断言——`开关本体顶面 + 触发件行程 ≤ 立柱/壳体顶面 − 线缆弯曲余量`；线缆出口必须在包络内，不得从立柱顶穿出。
2. **触发点早于硬限位**：运动件到达机械极限前 `≥ 1 mm`（本仓库取 1–2 mm）必须已触发开关。
3. **回零回退 + 软件上限**：回零后回退固定量（参考 Grbl 3.0 mm / 学员 10 mm，按机构刚度取值），回零方向设软件行程上限。
4. **安装座**：开关装固定侧、触发件装运动侧；安装板留可调余量；显式留螺丝与工具空间；无原厂模型先卡尺实测。

### 4.2 光感 / ToF 窗口（对应“黑片浮贴曲面陶壳”）

1. 窗口必须**沉台 + 内侧挡光环/隔墙 + 固定结构（螺丝或卡扣）**，禁止贴片式“浮贴”。
2. 多器件阵列逐器件加隔墙限定视场。
3. 分体壳做止口防漏光。
4. 文档写明环境光假设与误判率；窗口材料按透光/遮光属性选（烟色亚克力≠遮光）。

### 4.3 线束与接线表达

1. 子组件之间必须可插拔；功率/信号分级；统一热缩 + 套管 + 线夹。
2. 接线用**引脚映射表（功能 / 引脚名 / 引脚号）+ 真实器件接线图**，而不是软件框图（详见 [RES-0013](RES-0013-fabacademy-wiring-diagram-and-doc-standards.md)）。
3. 可维护性写成可验证指标：拆下 N 块外板可接触全部接插件。

## 五、证据边界

- 全部为**外部一手实录**（学员自述 + 自测数值），本地未复现，标 `E1`；不得据此把任何技能卡升级为 `E2/E3`。
- 学员自测数值受其设备、材料与测量方式限制（例如 VL53L1X 的 5 mm 精度为其单板实测）。
- 2026 届（98 人有 System Integration 页面）与 2024 届（221 人）已完成首页抓取，2025 届已完成内容级快筛；跨届交叉验证见 [LSN-0009](../knowledge/lessons/LSN-0009-limit-switch-and-homing-envelope.md)、[LSN-0010](../knowledge/lessons/LSN-0010-optical-sensor-window-and-light-leakage.md)、[LSN-0011](../knowledge/lessons/LSN-0011-harness-connectors-and-serviceability.md)。
- **2024 届交叉验证（已落盘）**：三届合计 79 条抽取 / 38 位独立学员。2024 届新增三类同源证据——①开关座按数据手册尺寸建模并单独设计打印固定件（agrilab/alexis-lepage），到货型号不符即需重设计且孔位需 +0.5 mm 公差（barcelona/andrea-rubio）；②壳体用导墙定位 PCB 并为 ToF 开无遮挡窗口（barcelona/michael-tucci）；③线束失效清单与“结构须为线缆出口预留空间”（bangor/megan-round，GX-16 4 芯键控航插 / 21 AWG）。三类均与本仓库机械含羞草待返工项一一对应。

## 六、原始 URL 清单

| 学员 / 来源 | URL |
|---|---|
| leon / david-fernandez (2025) | https://fabacademy.org/2025/labs/leon/students/david-fernandez/assignments/week16.html |
| egypt / doaa-elbess (2025) | https://fabacademy.org/2025/labs/egypt/students/doaa-elbess/assignments/Week12/week12.html |
| kamplintfort / mikanils-gunther (2025) | https://fabacademy.org/2025/labs/kamplintfort/students/mikanils-gunther/assignments/week12.html |
| ilmenau / benedikt-feit (2025) | https://fabacademy.org/2025/labs/ilmenau/students/benedikt-feit/week12/ |
| kochi / ashish-joy (2025) | https://fabacademy.org/2025/labs/kochi/students/ashish-joy/assignments/week12.html |
| puebla / leonardo-zamora (2025) | https://fabacademy.org/2025/labs/puebla/students/leonardo-zamora/assignments/week12/week12.html |
| charlotte / elle-hahn (2025) | https://fabacademy.org/2025/labs/charlotte/students/elle-hahn/assignments/week16/ |
| charlotte / noah-smith (2025) | https://fabacademy.org/2025/labs/charlotte/students/noah-smith/weeks/week9/week9.html |
| reykjavik / magnus-petursson (2025) | https://fabacademy.org/2025/labs/reykjavik/students/magnus-petursson/assignments/week10/ |
| reykjavik / magnus-petursson (2025) | https://fabacademy.org/2025/labs/reykjavik/students/magnus-petursson/assignments/week16/ |
| bottrop / annasophia-brokuf (2025) | https://fabacademy.org/2025/labs/bottrop/students/annasophia-brokuf/assignments/16/ |
| bottrop / annasophia-brokuf (2025) | https://fabacademy.org/2025/labs/bottrop/students/annasophia-brokuf/assignments/13/ |
| kochi / abin-mathew (2025) | https://fabacademy.org/2025/labs/kochi/students/abin-mathew/projects/final-project/ |
| kochi / akash-edamana (2025) | https://fabacademy.org/2025/labs/kochi/students/akash-edamana/Template/Week_15.html |
| isafjordur / johannes-andresson (2025) | https://fabacademy.org/2025/labs/isafjordur/students/johannes-andresson/assignments/week16/ |
| aalto / sara-kutkova (2024) | https://fabacademy.org/2024/labs/aalto/students/sara-kutkova/documentation/week16/ |
| 官方评估标准 (2025) | https://fabacademy.org/2025/nueval/system_integration.html |
| 官方评估标准 (2025) | https://fabacademy.org/2025/nueval/project_requirements.html |
