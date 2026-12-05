# AI Digital Fabrication｜AI 数字制造

> 从 Fab Academy 的能力骨架出发，研究 AI 如何改变数字制造，并用可复现的实验与真实项目公开验证。

### 👉 人类读者推荐直接打开：[交互式 3D 驾驶舱与 Maker 复刻指南（在线网页版）](https://mouseart2025.github.io/ai-digital-fabrication/projects/01-fab-genome/guide/)
> 内含**实时 Three.js 3D 视口与双动力路线切换**（路线 B 1218-N20 蜗轮四面锁紧 / 路线 A Seeed Grove-Servo 全Seeed极简版）、**8 步装配动画**、**Live 3D 工程视图**、**9/9 DRC 圆形 PCB 与丝印检视器**、**11 个水密 STL 下载**与 **G1–G5 现场验收进度表**。
> （离线本地查看可直接用浏览器打开 [`projects/01-fab-genome/guide/index.html`](projects/01-fab-genome/guide/index.html)｜公开文档站：[mouseart2025.github.io/ai-digital-fabrication](https://mouseart2025.github.io/ai-digital-fabrication/)）

---

**当前状态：** v0.1；公开文档站已上线，Project 01（机械含羞草：方案 A 木片折叶 + 方案 B 磨砂折纸双变体）已完成全部数字设计与软件验证包（`Log 00`～`Log 06` + 交互式 HTML 指南），已具备现场检视与物理制造验收条件。  
**分阶段路线：** Project 01（机械含羞草桌面小灯，跑通全栈工具链） → Project 02（基于现有桌面 3D 打印机改造的开源 PCB 导电银浆/锡膏直写模组）。  
**已确认边界：** Fab Lab、原型开发与小批量硬件系统；标榜项目不作为案例来源。  
**首项目技术起点：** XIAO + Grove 行为原型、自制 2 层 PCB 最终电子系统、激光切割与 3D 打印；底层采用只读 `Platform` 底座 + 可变 `Genome` 花冠分层设计。

## 项目主张

本项目不是 AI 工具收藏夹，也不以“无人值守制造”为目标。它试图建立一套面向 Fab Lab、原型开发与小批量硬件实践的新方法：

**需求 → 设计 → 制造文件 → 实物加工 → 测试反馈 → 文档复现**

Fab Academy 提供传统能力基线；AI 研究、工具调用、自动验证、安全审核与物理反馈构成新的横向能力层。

## 四类核心产物

1. **能力地图**：每个技能点包含传统目标、AI 可承担任务、输入输出、人类审核点、验证方法和能力缺口。
2. **自主迭代学习知识库**：持续跟踪来源与资源，提炼实践经验、模式和反模式，并驱动下一轮研究。
3. **研究证据**：工具、论文、模型、工作流和案例必须映射到技能点，并注明来源、适用边界与证据强度。
4. **实验与项目**：通过可复现的小实验和端到端标杆项目，验证方法是否真的有效。

## 目录

```text
.
├── AGENTS.md             # 面向协作 AI Agent 的操作契约与红线
├── context/              # 共享物理环境、设备、材料与板厂工艺基线
├── docs/                 # PRD、原则、决策与方法说明
├── skills/               # 能力骨架与技能点卡片
│   └── nodes/
├── research/             # AI 进展、工具、论文、仓库与案例卡片（RES-XXXX）
├── knowledge/            # 来源注册、研究队列、经验复用与阶段复盘
├── experiments/          # 针对单项能力或工作流的可复现实验（EXP-XXXX）
├── projects/             # 端到端数字制造标杆项目、HTML 交互指南与公开 Build Log
├── scripts/              # 仓库结构、链接与证据门禁校验脚本
└── templates/            # 过程日志、技能点、资源/研究、实验、经验与复盘模板
```

## 从这里开始

- **[交互式 3D 驾驶舱与 Maker 复刻指南（在线网页版）](https://mouseart2025.github.io/ai-digital-fabrication/projects/01-fab-genome/guide/)**（推荐先看这个；源码见 [`projects/01-fab-genome/guide/index.html`](projects/01-fab-genome/guide/index.html)）
- [物理制造与整机验收总清单（Markdown 版）](projects/01-fab-genome/reproduction/verification-checklist.md)
- [Log 00｜创意发散与先例调研（机械含羞草）](projects/01-fab-genome/log/log-00-ideation-and-precedents.md)
- [Log 01｜仓库治理与 GitHub Pages 上线](projects/01-fab-genome/log/log-01-git-and-public-site.md)
- [Log 02｜推杆尺寸与正式双变体 Genome](projects/01-fab-genome/log/log-02-spec-and-genome.md)
- [Log 03｜2D/3D 参数化 CAD 与激光切割图](projects/01-fab-genome/log/log-03-parametric-cad.md)
- [Log 04｜嵌入式固件生成与主动激励测试](projects/01-fab-genome/log/log-04-firmware-and-simulation.md)
- [Log 05｜数字切割与 3D 打印制造准备](projects/01-fab-genome/log/log-05-fabrication-prep.md)
- [Log 06｜自制 2 层 PCB 设计与限流通电测试](projects/01-fab-genome/log/log-06-pcb-design-and-bringup.md)
- [首项目总方案 v0.4](projects/01-fab-genome/experiment-plan.md)
- [AI Agent 协作操作契约（AGENTS.md）](AGENTS.md)
- [PRD v0.1 讨论稿](docs/PRD-v0.1.md)
- [物理环境与设备基线（Lab Profile）](context/lab-profile.md)

## 收录原则

- 先问“它改变了哪项能力”，再问“它是什么工具”。
- 工具演示不等于可复现能力，可复现能力不等于已通过真实项目验证。
- 所有关键结论保留来源、版本、日期、失败记录和适用边界。
- AI 可以生成设计与制造数据，但不能绕过材料、设备、电气和加工安全审核。

## 基线来源

- Fab Academy 2026 Schedule：https://fabacademy.org/2026/schedule.html
- Fab Academy 2026 Weekly Assignments（ChaiHuo）：https://fabacademy.org/2026/labs/chaihuo/docs/assignments_requirements/
