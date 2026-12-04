---
id: LOG-00
title: Log 00｜创意发散、先例调研与概念定义：机械含羞草（会呼吸的桌面折叶小灯）
project: 01-fab-genome
fab_modules: [FA-00, FA-16]
ai_crosscutting: [AI-00, AI-01, AI-06]
status: published
evidence: E1
date: 2026-12-04
---

# Log 00｜创意发散、先例调研与概念定义：机械含羞草

> **本节一句话总结：** 经过分阶段评估，正式确定 Project 01 为 **「会呼吸、会害羞的桌面折叶小灯（机械含羞草）」**——用“上下分体（通用底座 + 可变折叶花冠）”跑通完整的 AI 辅助数字制造与自制 PCB 工具链，为后续 Project 02（3D 打印机快换 PCB 银浆/锡膏模组）打下实操基础。

## 1. 本节目标与想法

- **对应 Fab Academy 要求**：Principles & Practices（提出初步构想、概念草图、明确做什么与不做什么）+ Applications & Implications 前置先例调研。
- **为什么选择“分阶段”而非直接做复杂机器**：
  - 在构思阶段，我们曾认真评估过“做一台 3D 打印 PCB 的设备”。调研表明，导电 FDM 耗材电阻过高或熔点过低（不适合常规焊接），而导电银浆直写需要亚 30 µm 级 Z 轴测高、200°C 固化与专用低温焊料，从零造整机直接撞上 Wave 3 的机器设计（`FA-11`），作为首项目压力过大。
  - 因此决定采用**两阶段升级路线**：
    - **Project 01（本项目）**：桌面智能小玩意——**机械含羞草（会呼吸、会害羞的桌面折叶小灯）**，完整跑通 `参数化 CAD → 仿真与原型 → 激光切割与 3D 打印 → 自制 2 层 PCB → 双变体 → GitHub 公开复现`。
    - **Project 02（远期进阶）**：基于现有桌面 3D 打印机改造的开源导电银浆/锡膏直写模组（参考 CERN OHL v2 开源注射器挤出头思路）。

### 核心概念定义（Concept Draft v1.0）

- **它是什么**：一盏摆在个人桌面或创客空间展台上的**互动折叶小灯**，外观灵感来自含羞草与光影折纸。
- **最打动人的 10 秒瞬间**：
  - 平时安静地像呼吸一样缓慢明暗微动；
  - 当手或人**突然靠近**时，它不会像普通感应灯那样“啪一下全亮”，而是像含羞草一样**害羞地迅速合拢叶片、灯光收敛变暗**；
  - 如果你**耐心停留在温和距离或轻触底座**，过几秒它会逐渐放松、缓慢舒展折叶，透出温暖的光影。
- **物理分层与 AI 协作价值（对接 Fab Genome 方法论）**：
  - **下部（冻结底座 `Platform`）**：3D 打印底座 + 自制 XIAO 2 层 PCB + 单舵机中心推杆机构 + 双传感器（接近 + 光照/触摸）+ 中心柔光 LED。
  - **上部（可变花冠 `Genome`）**：激光切割折叶/片层 + 3D 打印铰链卡扣。通过同一份结构化参数，AI 既能调整折叶数量、轮廓与开合幅度，也能同步调整“害羞阈值、退缩速度与恢复时长”，从而在**不改底座 PCB** 的前提下生出第二只性格与外观都不同的桌面小灯。

### 首版明确边界（做什么 / 不做什么）

- **首版要做**：单自由度低速舵机 + 中心直推杆驱动（避免复杂多连杆卡滞）；双输入通道（接近 + 光照或触摸）；4 种可观察状态（休眠呼吸、警觉观察、害羞合拢、熟悉舒展）且含时间迟滞；激光切割 + 3D 打印混合结构；自制 2 层 XIAO 载板 PCB；两个不同参数变体。
- **首版不做**：多自由度机械臂、云端大模型语音对话、锂电池快充、App 远程控制（保持纯本地离线运行，专注把机械顺滑度、自制 PCB 与 AI 制造闭环做到极致）。

## 2. 草图、先例与方案权衡

### 已拍板的双变体造型选型（A + B 组合）

- **变体 1（方案 A｜激光切割桦木片折叶）**：主打激光切割 + kerf 补偿工艺（`FA-02`），温润木质缝隙透出暖光，节奏偏谨慎、缓慢呼吸。
- **变体 2（方案 B｜半透明磨砂折纸 3D 打印花瓣）**：主打薄壁半透明 PETG/PLA 3D 打印工艺（`FA-04`），自带柔光扩散效果，共用同一通用机电底座 PCB，验证跨工艺双变体复用。

### 上下分体架构与中心直推杆原理图

![机械含羞草上下分体架构与中心直推杆原理图](assets/log-00-architecture.svg)

### 先例调研（4 个同类经典开源／Fab Academy 作品拆解）

| 先例名称与来源 | 机构与电子方案 | 亮点（值得借鉴） | 局限（我们要避开或超越） | 对本项目的启发 |
|---|---|---|---|---|
| **[GlowSense](https://fabacademy.org/2025/labs/kochi/students/ancy-roshan/final-project.html)**（Fab Academy 2025, Kochi Lab） | 超声波接近传感 + 花瓣开合机构 + 调光变色 LED | 完整的 Fab Academy 演进记录（从静态镂空灯升级为动态花瓣），情感表达自然 | 属于“越近越亮/越开”的线性响应，缺少迟滞与情绪反转；单件手工建模，无参数化变体 | 验证了“动态花灯”非常适合单周期 Fab Academy 项目；我们将升级为“靠近先害羞、停留才舒展”的非单调状态机 |
| **[Ever Blooming Mechanical Tulip](https://hackaday.io/project/164140-ever-blooming-mechanical-tulip)**（Jiří Praus, Hackaday.io） | 单颗小舵机 + 中心**直推杆（pushrod）**驱动 6 片花瓣 + 7 颗 NeoPixel + `TTP223` 电容触摸叶 + 木质底座 | **单舵机中心直推杆**是极稳的单自由度同步开合方案；花瓣合拢时透出叶脉光影极美 | 全手工铜丝焊接艺术品，复现门槛极高，无参数化 CAD 与标准 PCB | 直接借鉴其**中心直推杆同步驱动**和“合拢透光”美学，但改用激光切割 + 3D 打印 + 自制 PCB 实现人人可复现 |
| **[Blooming Marvelous Flower Lamp](https://www.instructables.com/Blooming-Marvelous-Flower-Lamp/)**（Instructables / Make Magazine） | 3D 打印半透明 PETG 铰接花瓣 + RC 舵机 + 不锈钢拉索 + 9 颗 LED + ESP8266 | 半透明 PETG 打印件自带柔光扩散效果；单舵机驱动整灯成本低 | 仅提供静态 `STL`（无法改花瓣数量、尺寸或材料厚度）；拉索长期使用易松弛跑偏 | 用 Code-CAD（`build123d`）替代静态 `STL`，并用刚性推杆/连杆替代柔性拉索 |
| **[The Mechanical Blooming Flower](http://archive.fabacademy.org/fabacademy2016/fablabaachen/students/197/projects/final_project.html)**（Fab Academy 2016, Fab Lab Aachen） | 光敏电阻 + 电机 + 花盆底座藏电路板 + 3D 打印机械花 | 经典的“花盆底座藏机电 + 上部花冠做表现”上下分体结构 | 直接借用 Thingiverse 现成模型，仅单输入（光照）单开关响应 | 直接采用其**上下分体架构**，把只读 `platform` 底座与可变 `genome` 花冠在物理上彻底解耦 |

## 3. AI 协作实录

| 环节 | 交给 AI 的任务与上下文 | AI 产出 | 人工审核与修改（采纳／改写／否决） |
|---|---|---|---|
| 前沿技术摸底 | 调研截至 2026.12 的 AI + CAD / EDA / 嵌入式前沿工具链 | 产出 [RES-0001](../../../research/RES-0001-build123d-and-mcp.md)～[RES-0008](../../../research/RES-0008-schgen-pcbschemagen-embedgym.md) 与 G0 技术栈建议 | 采纳调研结论入库；人工叫停“过早进实物”，要求按 Fab Academy 节奏从创意起步 |
| 方向可行性评估 | 评估“做一台 3D 打印 PCB 设备”是否超出当前能力范围 | 调研 Voltera V-One、导电耗材局限与 Allstruder 开源方案，建议切分为快换模组或留作 Project 02 | 采纳分阶段策略：将 PCB 打印模组记入 Project 02，首项目先做桌面智能小玩意 |
| 创意收敛、先例调研与概念草图 | 调研 4 个同类先例并生成 3 种风格草图 + 机构原理图 | 拆解 GlowSense、Mechanical Tulip 等 4 个先例，生成概念草图与矢量 SVG 架构图 | 人工拍板 **方案 A（木片折叶）+ 方案 B（磨砂折纸）** 作为双变体组合，完成 Log 00 定稿 |

## 4. 验证与踩坑记录

- **节奏纠偏记录**：早期在创意未定稿前，AI 过早生成了工程规格与占位样例（`rain-moss` / `sun-frond`）。现已明确其仅作 Schema 校验测试，正式创意以本节“机械含羞草”为准，并在 [Log 02](log-02-spec-and-genome.md) 中替换为正式双变体 `Genome`。
- **机构选型避坑（来自先例调研）**：对比拉索驱动与中心直推杆驱动后，首版优先锁定**单舵机 + 中心直推杆（Pushrod）**结构，避免柔性拉索松弛与多连杆装配卡滞。

## 5. 可复现源文件清单

- 上下分体与推杆矢量原理图：[assets/log-00-architecture.svg](assets/log-00-architecture.svg)
- 公开站配置：[mkdocs.yml](../../../mkdocs.yml)
- 过程日志模板：[templates/build-log.md](../../../templates/build-log.md)
- 首项目方法论框架：[projects/01-fab-genome/experiment-plan.md](../experiment-plan.md)
- 前沿调研证据包：[RES-0001](../../../research/RES-0001-build123d-and-mcp.md) ～ [RES-0008](../../../research/RES-0008-schgen-pcbschemagen-embedgym.md)

## 6. 本节沉淀（反哺技能树与知识库）

- **创意与工程解耦原则**：AI 擅长快速给出完整工程规格，但很容易让人跳过“真正想造什么”的创意打磨；按 Fab Academy 顺序先做 `Log 00`（创意 + 先例拆解 + 机构路线对比），能在画第一行 CAD 代码前就避开“拉索松弛”、“单输入无趣”等经典坑。
- **物理分体对应数据分层**：上下分体（通用机电底座 + 可替换折叶花冠）让“只读 `platform` + 可变 `genome`”从抽象概念变成了直观的物理结构。
