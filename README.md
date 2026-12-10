# AI Digital Fabrication｜AI 数字制造开源底座

**简体中文** ｜ [English](README.en.md)

[![Version](https://img.shields.io/badge/version-v0.6.2-0F766E?style=flat-square)](CHANGELOG.md) [![3D Showcase](https://img.shields.io/badge/3D_Showcase-8_Projects-D97706?style=flat-square)](https://mouseart2025.github.io/ai-digital-fabrication/showcase/) [![License](https://img.shields.io/badge/license-MIT_%2B_CC_BY--SA_4.0-18181B?style=flat-square)](LICENSE) [![CAD%20%2B%20EDA](https://img.shields.io/badge/Engine-WebGL_v1.3_%7C_KiCad_9_%7C_C%2B%2B_SIL-059669?style=flat-square)](tools/)

> **柴火创客空间 × Seeed Studio 开源共创计划（v0.6.2）**  
> 让人类创客、一线教师与 AI Agent 协同打造**真实可制造的开源硬件**——从想法直出可打印的 3D 结构、可投板的 PCB 工程、可烧录的固件，以及能在浏览器 360° 拆解装配的交互驾驶舱。

---

## 1. 这到底是什么项目？

如果你试过直接找通用 AI 帮你做硬件，大概率遇到过这些问题：外壳尺寸全靠猜、3D 打印件悬空炸面、电路图只是概念框图、PCB 根本不敢发板厂。

![人类创客、一线教师与 AI Agent 协同工作流](docs/assets/workflow-zh.svg)

**`ai-digital-fabrication` 是一套给 AI 装上“真实工程规范 + 实测器件库 + 自动质检门禁”的开源硬件底座与教学案例库。** 它包含四个部分：

1. **人机协作流程（`AGENTS.md`）**：规定 AI 必须先对齐需求、画概念草图、等人类拍板，再动手生成代码，不瞎猜、不跳步。
2. **实测器件与公差库（`catalog/`）**：收录 **18 张 Seeed 常用硬件实测尺寸卡**（附孔距、净空与数据来源）及实验室 3D 打印 / 激光切割公差基线。
3. **真引擎自动质检（`tools/`）**：用真实工业工具而非“AI 嘴上说没问题”把关——STL 水密与防穿模校验、KiCad 9 原理图 ERC 0 错 + 2 层 PCB 覆铜 DRC 0 错、真机固件编译与视觉自检。
4. **交互式 3D 交付驾驶舱（`showcase/`）**：每个项目自动编译为一个**零外网依赖的单文件 HTML**，打开浏览器就能旋转 3D 装配、一键平铺零件矩阵、看分步装配引导和 KiCad 原生图纸。

| 对比维度 | 普通 AI 聊天做硬件 | 接入本仓库底座的 AI 协同 |
|---|---|---|
| **器件尺寸与孔距** | 凭记忆估算，打出来装不进 | 强制查 `catalog/` 实测 YAML 卡，缺失先查官网资料核验 |
| **3D 结构与装配** | 只给概念图或易破面模型 | 零依赖脚本单源出图，强制过水密（`open_edges=0`）与干涉检查 |
| **电路与 PCB** | 概念连线图，无法打板 | KiCad 9 原生原理图（ERC 0 错）+ 双面覆铜 2 层 PCB（DRC 0 错）+ Gerber |
| **交付与教学体验** | 一堆零散文件和代码 | 1 个离线 3D 驾驶舱网页 + 完整可下载制造包，学生打开即懂 |

---

## 2. 先看成果：8 个可直接在线体验的 3D 工程驾驶舱

不需要安装任何软件，点击下方链接即可在桌面浏览器中 **360° 旋转模型、一键拆解零件矩阵、切换分步装配引导、查看 KiCad 9 原理图与 PCB 蓝图**：

- 👉 **[打开 AI 数字制造成果陈列馆（全部 8 个项目总览）](https://mouseart2025.github.io/ai-digital-fabrication/showcase/)**（本地克隆后也可双击 `showcase/index.html` 离线打开）

| 精选项目 | 生成方式 | 核心硬件与工艺 | 真引擎硬门禁实测 | 在线体验 |
|---|---|---|---|---|
| **机械含羞草桌面小灯** | 人机协作标杆（Project 01） | Ø78mm 圆形 2L PCB · 1218-N20 蜗轮自锁 · ISO-53 齿轮 · 木片/折纸双变体 | 9×STL 水密 · PCB 9/9 DRC PASS · 12 步装配动画 | [打开 3D 驾驶舱](https://mouseart2025.github.io/ai-digital-fabrication/projects/01-fab-genome/guide/) |
| **太阳能锂电户外微气象节点** | AI 盲测 **v0.6 首个满分**（pilot-09） | XIAO ESP32-S3 · 3 层斜百叶防雨罩 · 防穿刺独立电池仓 · SS34 + AO3401A 太阳能路径 | 9×STL 严格 2-流形 · KiCad 9 ERC 0 & DRC 0/0 · C++ SIL 672 周期实测 PASS | [打开 3D 驾驶舱](https://mouseart2025.github.io/ai-digital-fabrication/showcase/lipo-solar-node/) |
| **毫米波墨水屏状态看板** | AI 盲测 **v0.5 首个满分**（pilot-04） | XIAO ESP32-S3 · 24GHz 毫米波雷达 · 2.9" 电子纸 · 1.7mm 透波窗 · P-MOS 门控 | 3×STL 水密 · KiCad 9 原理图 ERC 0 & PCB DRC 0/0 · PlatformIO 真机编译 PASS | [打开 3D 驾驶舱](https://mouseart2025.github.io/ai-digital-fabrication/showcase/epaper-mmwave-sign/) |
| **端侧 AI 视觉双轴追踪云台** | AI 盲测精选（pilot-05） | XIAO ESP32-S3 · Grove Vision AI V2 · 双 ES08A · 62° 视场扩口 | 9×STL 水密 & 双轴扫掠 0 干涉 · KiCad 9 原理图 ERC 0 & PCB DRC 0/0 · 真机编译 PASS | [打开 3D 驾驶舱](https://mouseart2025.github.io/ai-digital-fabrication/showcase/vision-ai-gimbal/) |
| **桌面智能语音交互终端** | AI 盲测 **v0.5 保留集满分**（pilot-06） | Ø150 扁圆声学盒 · reSpeaker XVF3800 · MAX98357A · 物理 DPDT 硬静音 | 5×STL 水密 · 双面覆铜 PCB DRC 0/0（0 锯齿）· KiCad 9 原理图 ERC 0 | [打开 3D 驾驶舱](https://mouseart2025.github.io/ai-digital-fabrication/showcase/voice-hub/) |
| **桌面智能微气候浇花器** | AI 盲测 **Wave 4 保留集满分**（pilot-07） | XIAO ESP32-S3 · 干湿分舱 ≥6mm 围堰 + 滴水弯 · 5V 水泵续流保护 · 抽屉水箱 | 8×STL 水密 · KiCad 9 原理图 ERC 0 & PCB DRC 0/0（0 锯齿）· 防干烧单测 | [打开 3D 驾驶舱](https://mouseart2025.github.io/ai-digital-fabrication/showcase/smart-planter/) |
| **桌面旋钮快捷键/MIDI 控制台** | AI 盲测 **Wave 4 保留集满分**（pilot-08） | XIAO ESP32-S3 · 12° 倾角机身 · 4×MX 机械轴定位板 · EC11 滚花旋钮 · 4 路导光柱 | 8×STL 水密 · KiCad 9 原理图 ERC 0 & PCB DRC 0/0（0 锯齿）· 32 项单测 | [打开 3D 驾驶舱](https://mouseart2025.github.io/ai-digital-fabrication/showcase/macro-knob-deck/) |
| **混合工艺智能分类垃圾桶** | AI 盲测精选（pilot-03） | 3mm 桦木板激光切割壳体 + 3D 打印舵机连杆 + XIAO 主控 PCB | 激光/3D 混合结构 · KiCad 9 DRC 0 错 · 适合 1 天工作坊复现 | [打开 3D 驾驶舱](https://mouseart2025.github.io/ai-digital-fabrication/showcase/smart-bin/) |

---

## 3. 怎么用？（按你的角色选一条路）

### 角色 A｜创客教师 / 课堂展示（0 代码，1 分钟上手）

1. **课堂/分享直接演示**：直接打开 [在线成果陈列馆](https://mouseart2025.github.io/ai-digital-fabrication/showcase/) 或参考 [《15 分钟现场演示节奏卡》](docs/DEMO-GUIDE-for-teachers.md)，用鼠标带着学生拆解 3D 结构、看线束走线和双面 PCB。
2. **直接复刻进实验室**：参考标杆项目的 [《实物制造与拍照记录说明书》](projects/01-fab-genome/reproduction/manufacturing-guide.md) 与 [《物理验收总清单》](projects/01-fab-genome/reproduction/verification-checklist.md) 开展教学。
3. **没有编程环境也能参与共创**：见 [《创客教师共创指南》](CONTRIBUTING.md)（含**用你熟悉的豆包 / ChatGPT / Kimi / Claude 网页版直接参与的方法**）。

### 角色 B｜创客 / 老师想让 AI 帮自己做一个新硬件（人类 + AI 协同 · 3 步开始）

**第 1 步：把仓库克隆到本地，并用你的 AI 编程工具打开整个文件夹**

```bash
git clone https://github.com/mouseart2025/ai-digital-fabrication.git
cd ai-digital-fabrication
```

支持 **Cursor、Claude Code、Gemini CLI、Windsurf、豆包工作台** 等任意支持读取本地目录的 AI 工具（它们会自动读取根目录的 `AGENTS.md` / `.cursorrules` / `CLAUDE.md`）。

**第 2 步：在 AI 对话框里复制粘贴这句开场白（替换括号里的想法）**

> 请先阅读根目录的 `AGENTS.md`，严格按 Fab Academy 6 阶段门禁流帮我设计一个新硬件项目：  
> **【我想做一个：放在书桌上的空气质量提醒小摆件，用 XIAO ESP32-S3 + 传感器，桌面 3D 打印，最好能接 Type-C 供电】**  
> 先进入 **Stage 0**，用简短问题跟我对齐需求并产出 `prd.md`，**等我确认后再画概念草图，不要直接写代码**。

**第 3 步：跟着 3 个关键人工签核点推进**

1. **拍板需求（Gate 0）**：确认 AI 写的 1 页纸 `prd.md`（尺寸、供电、功能边界、手头设备）。
2. **拍板草图（Gate 1）**：确认外观三视图、分件装配思路与选用的 `catalog/` 器件。
3. **自动产出与验收（Gate 2）**：AI 自主生成 STL / KiCad 9 原理图与 PCB / 固件 / 3D 驾驶舱并跑通自动门禁；你在浏览器检视无误后，即可导出文件进行 3D 打印、激光切割与 PCB 打板。

> 更详细的图文步骤与环境准备，见 [《3 分钟上手指南》](docs/START-YOUR-PROJECT.md)。

### 角色 C｜开发者 / 实验室想单独调用硬门禁与工具链（CLI 速查）

- **基础环境**：Python 3.10+（仓库核心工具链尽量保持零第三方重依赖；涉及高级 3D 布尔运算可选 `manifold3d`）。
- **可选真引擎（强烈推荐装上以启用全量硬门禁）**：
  - [KiCad 9.0+](https://www.kicad.org/download/)（启用原生原理图 ERC、`ZONE_FILLER` 铺铜、PCB DRC 与 Gerber/SVG 导出）
  - `arduino-cli` 或 PlatformIO（启用 ESP32/MCU 真实编译验证）

```bash
# 1. 校验整个仓库的器件卡、文档与链接完整性
python3 scripts/validate_repo.py

# 2. 校验 3D STL 水密流形（open_edges == 0）
python3 tools/fab_gates/stl_gate.py <你的STL目录>

# 3. 运行 KiCad 9 原生铺铜 + DRC + 蓝图检查（也支持传入 .kicad_sch 跑 ERC）
python3 tools/fab_gates/kicad_gate.py <你的板卡.kicad_pcb>

# 4. 将清单编译为离线 WebGL 3D 驾驶舱（v1.3）
python3 tools/fab_cockpit/build_cockpit.py <你的项目>/guide/cockpit-manifest.json
```

---

## 4. 邀请创客教师与开源伙伴一起共创

AI 时代最稀缺的不是“更会聊天的模型”，而是**一线教师用游标卡尺量出来的真实孔距、在课堂踩过的真实机电坑，以及贴近学生的真实题目**。

你不需要会写 Python，也不需要熟悉 Git 命令行——**15 分钟就能通过 GitHub Issues 中文表单完成一次共创**（详见 [《创客教师共创指南》](CONTRIBUTING.md)）：

1. **量一张实测器件卡**：量出常用传感器/舵机/屏幕的外形与孔距，补进 `catalog/seeed-cots/`，让全网 AI 不再瞎猜尺寸。
2. **投稿一道真实课堂题目**：把创客课作业或竞赛题写成 1 页需求卡，我们用多个大模型盲测并把 3D 驾驶舱反哺课堂。
3. **校准你的实验室公差**：分享你们学校 3D 打印机与激光切割机的实测装配间隙。
4. **沉淀一条防踩坑经验**：把学生和 AI 最常犯的机电错误写成经验卡 `LSN-XXXX`，写入规则后全网 Agent 永久避坑。
5. **认领一次实物打样验收**：从 `showcase/` 挑一个项目打印或打板，反馈实物装配体验。

---

## 5. 仓库结构与文档索引

<details>
<summary>点击展开完整目录结构与核心文档索引</summary>

```text
.
├── AGENTS.md             # 面向 AI Agent 的统一工程契约与安全红线（AI 入口）
├── CONTRIBUTING.md       # 创客教师与开源伙伴共创指南（含零代码与通用 AI 参与法）
├── showcase/             # 精选离线/在线交互式 3D 驾驶舱成果陈列馆（8 个项目）
├── catalog/              # 18 张实测 Seeed COTS 器件 YAML 卡 + 实验室公差表
├── tools/                # 确定性工具链（fab_gates / fab_cockpit v1.3 / fab_sch / fab_cad / fab_wiring）
├── evals/                # Fab Academy 影子盲测题库与自动评分裁判脚本
├── projects/             # 端到端数字制造标杆项目（Project 01 机械含羞草全套日志与制造包）
├── knowledge/            # 25 条实证经验卡（LSN-0001~0025）与 5 篇阶段工程复盘（REVIEW-0001~0005）
├── research/             # 前沿 AI + EDA/CAD 调研证据卡（RES-0001~0015）
├── skills/               # Fab Academy 2026 能力骨架与技能点卡片
├── context/              # 柴火实验室设备、材料与板厂工艺基线（Lab Profile）
├── docs/                 # 上手指南、教师演示节奏卡与系统架构文档（ARCH v0.3）
├── scripts/              # 仓库校验（validate_repo.py）、新项目脚手架与盲测编排脚本
└── templates/            # PRD、器件卡、经验卡、实验与复盘标准模板
```

- **在线文档站**：[https://mouseart2025.github.io/ai-digital-fabrication/](https://mouseart2025.github.io/ai-digital-fabrication/)
- **新手与演示**：[3 分钟上手指南](docs/START-YOUR-PROJECT.md) ｜ [15 分钟教师现场演示节奏卡](docs/DEMO-GUIDE-for-teachers.md) ｜ [创客教师共创指南](CONTRIBUTING.md)
- **架构与契约**：[AI Agent 协作契约（AGENTS.md）](AGENTS.md) ｜ [系统架构 ARCH v0.3](docs/ARCH-v0.3-self-evolving-fab-agent.md) ｜ [实验室基线（Lab Profile）](context/lab-profile.md)
- **标杆项目日志**：[Log 00 创意](projects/01-fab-genome/log/log-00-ideation-and-precedents.md) ｜ [Log 03 参数化 CAD](projects/01-fab-genome/log/log-03-parametric-cad.md) ｜ [Log 06 自制 2 层 PCB](projects/01-fab-genome/log/log-06-pcb-design-and-bringup.md)

</details>

---

## 6. 适用边界与安全声明

- **当前生态重心**：实测器件库优先覆盖 **Seeed Studio XIAO + Grove** 教学常用生态，结构工艺聚焦桌面 **FDM 3D 打印、激光切割与 2 层 FR-4 PCB**；非常欢迎社区扩展 ESP32/RP2040/Arduino/树莓派等其他生态器件卡。
- **物理安全红线**：自动化门禁能大幅消灭几何破面、短路、漏连与尺寸臆造，但**不能替代人类实物核验**。投板打样、首件试装、限流通电、散热测试与所有涉及市电/锂电安全的操作，必须由人类在实验室按规程亲自确认。

---

## 7. 开源协议（License）

本项目采用**代码与内容双协议**，方便个人创客、学校课堂与开源社区放心使用、修改与再分发：

| 仓库内容范围 | 适用协议 | 简要说明 |
|---|---|---|
| **代码、工具链、生成器与嵌入式固件**（`tools/`、`scripts/`、`firmware/` 等） | **[MIT License](LICENSE)** | 可自由用于个人、教学或商业项目，保留版权声明即可 |
| **文档、教案、经验卡、器件实测卡与开源硬件设计**（`docs/`、`knowledge/`、`catalog/`、`projects/`、`showcase/` 的 CAD/PCB 设计） | **[CC BY-SA 4.0](LICENSE-CONTENT.md)** | 可自由教学、改编与分享，需署名来源并以相同协议回馈社区 |

**基线参考**：[Fab Academy 2026 Schedule](https://fabacademy.org/2026/schedule.html) ｜ [Fab Academy 2026 Weekly Assignments (ChaiHuo)](https://fabacademy.org/2026/labs/chaihuo/docs/assignments_requirements/)
