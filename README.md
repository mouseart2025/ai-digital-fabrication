# AI Digital Fabrication｜AI 数字制造开源底座（v0.5）

> **柴火创客空间 × Seeed Studio 开源共创计划**  
> 从 Fab Academy 的能力骨架出发，打造一套让**人类创客、一线教师与 AI Agent 共同遵守**的数字制造工程底座：不只聊想法，而是用真引擎硬门禁把想法变成可打印、可打板、可复现的真实硬件。

### 👉 首次访问？推荐直接打开交互入口

- **[AI 数字制造成果陈列馆（在线 3D 交互画廊）](https://mouseart2025.github.io/ai-digital-fabrication/showcase/)**（本地离线请用浏览器打开 `showcase/index.html`）（在线文档站：[mouseart2025.github.io/ai-digital-fabrication](https://mouseart2025.github.io/ai-digital-fabrication/)）  
  一站体验 **5 个真实工程项目的 WebGL 交互式 3D 驾驶舱**：支持在线旋转、爆炸视图、一键「零件矩阵」平铺、分步装配引导、KiCad 9 原生原理图与双面覆铜 PCB 蓝图。
- **[机械含羞草标杆 3D 驾驶舱（在线版）](https://mouseart2025.github.io/ai-digital-fabrication/projects/01-fab-genome/guide/)** ｜ **[3 分钟上手指南](docs/START-YOUR-PROJECT.md)** ｜ **[创客教师共创指南（邀请加入）](CONTRIBUTING.md)**

## 这套仓库和普通“用 AI 聊天做硬件”有什么不同？

普通对话模型画出的硬件往往停留在“纸面方案”，一进实验室就尺寸对不上、打印悬空炸面、PCB 不敢投板。本仓库通过**工程契约 + 实测数据 + 真引擎硬门禁**把 AI 拉回真实物理世界：

- **统一 AI 协作契约（`AGENTS.md`）**：克隆仓库并用 Cursor / Claude Code / Gemini CLI / Windsurf 打开，AI 自动接管 Fab Academy 6 阶段流程（PRD → 概念草图 → 器件核验 → 机电软同源生成 → 硬门禁自修 → 驾驶舱交付）。
- **实测器件与公差底座（`catalog/`）**：内置 **18 张 Seeed COTS 器件 YAML 卡**（明确标注 `E1/E2/E3` 尺寸证据等级，杜绝瞎猜孔距）与实验室加工公差表（`catalog/tolerances.yaml`）。
- **真引擎自动化硬门禁（`tools/fab_gates/`）**：
  - **3D 结构**：STL 水密流形校验（`open_edges=0`）+ 静态/扫掠干涉检查；
  - **电子 EDA**：KiCad 9 原生原理图编译与 ERC 0 错误（`tools/fab_sch/`）+ 2 层 PCB 铺铜与 DRC 0 错误 + 0°/45°/90° 走线与丝印防压焊盘校验；
  - **嵌入式固件**：静态校验 + `arduino-cli` / PlatformIO 真实 MCU 编译与宿主单测；
  - **交互驾驶舱（`tools/fab_cockpit/` v1.2）**：零 CDN 单文件离线 HTML，内置真 STL WebGL 3D、零件矩阵、分步装配引导与原理图/PCB 蓝图。

## 精选成果示例（全部通过自动化硬门禁）

| 项目 | 类型 | 核心硬件与工艺 | 硬门禁实测结果 | 在线 3D 交互体验 |
|---|---|---|---|---|
| **机械含羞草桌面小灯** | 人机协作标杆（Project 01） | Ø78mm 圆形 2L PCB · 1218-N20 蜗轮自锁 · ISO-53 齿轮 · 木片/折纸双变体 | 9×STL 水密 · PCB 9/9 DRC PASS · 12 步装配动画 | [打开在线驾驶舱](https://mouseart2025.github.io/ai-digital-fabrication/projects/01-fab-genome/guide/) |
| **端侧 AI 视觉双轴追踪云台** | AI 盲测精选（pilot-05） | XIAO ESP32-S3 · Grove Vision AI V2 · 双 ES08A · 62° 视场扩口 | 9×STL 水密 & 双轴扫掠 0 干涉 · KiCad 9 原理图 ERC 0 & PCB DRC 0/0 · 真 ESP32 编译 PASS | [打开在线驾驶舱](https://mouseart2025.github.io/ai-digital-fabrication/showcase/vision-ai-gimbal/) |
| **桌面智能语音交互终端** | AI 盲测精选（pilot-06） | Ø150 扁圆声学盒 · reSpeaker XVF3800 · MAX98357A · 物理 DPDT 硬静音 | 8×真圆弧 STL 水密 · Ø120 双面覆铜 PCB DRC 0 错 · KiCad 9 原理图 ERC 0 错 | [打开在线驾驶舱](https://mouseart2025.github.io/ai-digital-fabrication/showcase/voice-hub/) |
| **毫米波墨水屏状态看板** | AI 盲测 **v0.5 首个满分**（pilot-04） | XIAO ESP32-S3 · 24GHz 毫米波雷达 · 2.9" 电子纸 · 1.7mm 透波窗 · P-MOS 门控 | 3×STL 水密 · KiCad 9 原理图 ERC 0 & PCB DRC 0/0 · PlatformIO 真机编译 PASS + 101 项单测 | [打开在线驾驶舱](https://mouseart2025.github.io/ai-digital-fabrication/showcase/epaper-mmwave-sign/) |
| **混合工艺智能分类垃圾桶** | AI 盲测精选（pilot-03） | 3mm 桦木板激光切割壳体 + 3D 打印舵机连杆 + XIAO 主控 PCB | 激光/3D 混合结构 · KiCad 9 DRC 0 错 · 1 天工作坊可复现 | [打开在线驾驶舱](https://mouseart2025.github.io/ai-digital-fabrication/showcase/smart-bin/) |

> 本地离线演示：克隆仓库后直接用浏览器双击打开 `showcase/index.html` 即可，零外网依赖。

## 邀请创客教师与开源伙伴一起共创

这个项目不追求“AI 取代老师”，而是希望把**一线创客教师在实验室积累的真实尺寸、工艺公差、教学题目和避坑经验**沉淀成开源公共基础设施。

你不需要会写 Python 或熟悉复杂的 Git 操作——**15 分钟即可完成一次高质量共创**（详见 [《创客教师共创指南》](CONTRIBUTING.md)）：

1. **量一张实测器件卡**：拿游标卡尺量手头常用模块（传感器、舵机、屏幕）的孔距与尺寸，补进 `catalog/seeed-cots/`，让全网 AI 不再瞎猜外壳孔位。
2. **投稿一道真实课堂题目**：把你常带的创客课/竞赛题写成 1 页需求卡加入 `evals/`，我们将用多个大模型跑盲测并把可交互 3D 驾驶舱反哺课堂。
3. **校准你的实验室公差**：提交本校 3D 打印机与激光切割机的实测间隙与热熔孔径，让底座适配更多真实设备。
4. **沉淀一条防踩坑经验**：把学生和 AI 最常犯的机电错误写成经验卡 `LSN-XXXX`，写入规则后全网 Agent 永久避坑。
5. **认领一次实物打样验收**：从 `showcase/` 选一个项目打印或打板，拍照反馈 G1–G5 实测体验，帮助我们闭环最后 1 公里。

> **零代码参与入口**：直接前往 GitHub 仓库的 **Issues → New issue**，选择中文模板表单填写提交即可；所有共创者均会在对应器件卡/经验卡与项目致谢名单中明确署名。

## 目录结构

```text
.
├── AGENTS.md             # 面向 AI Agent 的统一工程契约与安全红线（核心入口）
├── CONTRIBUTING.md       # 创客教师与开源伙伴共创指南（含 5 条低门槛路径）
├── showcase/             # 精选离线/在线交互式 3D 驾驶舱成果陈列馆
├── catalog/              # 18 张实测 Seeed COTS 器件 YAML 卡 + 实验室公差表
├── tools/                # 零依赖确定性工具链（fab_gates / fab_cockpit v1.2 / fab_sch / fab_cad / fab_wiring）
├── evals/                # Fab Academy 影子盲测题库（6 道真实分级考题与自动评分脚本）
├── projects/             # 端到端数字制造标杆项目（Project 01 机械含羞草全套 Build Log 与制造包）
├── knowledge/            # 20 条实证经验卡（LSN-0001~0020）、阶段复盘（REVIEW）与来源注册表
├── research/             # 前沿 AI + EDA/CAD 调研证据卡（RES-0001~0015）
├── skills/               # Fab Academy 2026 能力骨架与技能点卡片
├── context/              # 柴火实验室设备、材料与板厂工艺基线（Lab Profile）
├── docs/                 # 架构文档（ARCH v0.3）、3 分钟上手指南与教师现场演示节奏卡
├── scripts/              # 仓库校验（validate_repo.py）、新项目脚手架与盲测编排脚本
└── templates/            # PRD、器件卡、经验卡、实验与复盘标准模板
```

## 从这里开始

- **[AI 数字制造成果陈列馆（在线版）](https://mouseart2025.github.io/ai-digital-fabrication/showcase/)** ｜ **[创客教师共创指南](CONTRIBUTING.md)** ｜ **[3 分钟上手指南](docs/START-YOUR-PROJECT.md)**
- **[创客教师 15 分钟现场演示节奏卡](docs/DEMO-GUIDE-for-teachers.md)** ｜ **[系统架构 ARCH v0.3](docs/ARCH-v0.3-self-evolving-fab-agent.md)** ｜ **[AI Agent 协作契约（AGENTS.md）](AGENTS.md)**
- **[标杆项目：机械含羞草 3D 驾驶舱（在线版）](https://mouseart2025.github.io/ai-digital-fabrication/projects/01-fab-genome/guide/)** ｜ [物理验收总清单](projects/01-fab-genome/reproduction/verification-checklist.md) ｜ [Log 00 创意](projects/01-fab-genome/log/log-00-ideation-and-precedents.md) ｜ [Log 03 参数化 CAD](projects/01-fab-genome/log/log-03-parametric-cad.md) ｜ [Log 06 自制 2 层 PCB](projects/01-fab-genome/log/log-06-pcb-design-and-bringup.md)
- [物理环境与设备基线（Lab Profile）](context/lab-profile.md) ｜ [PRD v0.1 讨论稿](docs/PRD-v0.1.md)

## 收录原则

- 先问“它改变了哪项能力”，再问“它是什么工具”。
- 工具演示不等于可复现能力，可复现能力不等于已通过真实项目验证。
- 所有关键结论保留来源、版本、日期、失败记录和适用边界。
- AI 可以生成设计与制造数据，但不能绕过材料、设备、电气和加工安全审核。

## 基线来源

- Fab Academy 2026 Schedule：https://fabacademy.org/2026/schedule.html
- Fab Academy 2026 Weekly Assignments（ChaiHuo）：https://fabacademy.org/2026/labs/chaihuo/docs/assignments_requirements/
