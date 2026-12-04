---
id: LSN-0001
title: 双界面交付：Markdown 给 Git/Agent，3D+PCB 交互 HTML 给人类检视
type: lesson
source_experiments: []
source_projects: [01-fab-genome]
skills: [FA-00, FA-18, AI-06, AI-09]
applies_to_process: [documentation, review, assembly]
applies_to_hardware: [all]
applies_to_tools: [html5, threejs, mkdocs]
lifecycle: draft
evidence: E2
created: 2026-12-04
last_reused: 2026-12-04
supersedes: []
---

# LSN-0001｜双界面交付：Markdown 给 Git/Agent，3D+PCB 交互 HTML 给人类检视

## 一句话经验

在数字制造项目中，当仅用分散的 Markdown 表格和静态 2D 框图交付设计结果时，人类制作者难以建立空间与装配直觉；改为保留 Markdown/JSON 作机器事实源、同时生成一个包含 3D WebGL 爆炸装配、2 层 PCB 分层检视器与页内格式化手册的单页 `guide/index.html`，可显著提升人类检视与现场实操效率。

## 来源与上下文

- 来源项目：[Project 01 机械含羞草](../../projects/01-fab-genome/guide/index.html)（2026-12-04）
- 触发反馈：人类检视阶段明确反馈纯 Markdown 文档与分散目录难以理解、点击 `.md` 链接直接显示源码、平面图缺乏立体装配直觉且看不到电路板真实样子。

## 预期与实际

- 预期：结构化 Markdown + 矢量 SVG 已足够支持人类照做。
- 实际：本机 `file://` 与 MkDocs 站均无法直接把从 HTML 跳转的 `.md` 渲染为可读页面，且 2D 平面图无法传达圆柱底座内部 PCB、舵机、直推杆与花瓣的 3D 空间关系。
- 结果类型：数字交付体验与可用性验证。

## 原始证据

- 交互式 3D + PCB 交付页：[projects/01-fab-genome/guide/index.html](../../projects/01-fab-genome/guide/index.html)
- 链接审计结果：15 处相对引用 0 断链、0 裸 `.md` 源码链接（Git 提交 `61d04be`）。

## 根因与替代解释

- **根因**：把“适合 AI 读写和 Git diff 的格式（Markdown/JSON）”误当成了“适合人类空间理解和现场装配的格式”。

## 修复与复测

- 升级 `guide/index.html`：加入 Three.js 3D 实时运动与 6 步爆炸装配、交互式 2 层 PCB 分层检视器、页内 HTML 弹窗手册与 `localStorage` 持久化现场勾选表，并用 Python 审计脚本强制断言 `0 raw .md links`。

## 可复用规则

1. **所有后续硬件项目的“设计完成态”必须标配 `projects/<project>/guide/index.html`**，作为人类检视与现场制造的唯一主入口。
2. HTML 指南内禁止直接链接 `.md` 文件；阅读类手册（制造指南、BOM、PCB 任务书、通电检查表）必须在页内以格式化 HTML 弹窗或分栏呈现。
3. 3D 机械与 2 层 PCB 必须提供交互式可视化（3D 旋转/透视/爆炸 + PCB 分层/网络高亮），不能只放文字规格。

## 适用与不适用条件

- 适用：所有包含结构装配、电路板和现场验证步骤的 Fab Lab / 硬件原型项目。
- 不适用：纯算法库或无物理实体的软件工具。

## 反模式

- **纯 Markdown 表格轰炸**：把几十个尺寸、引脚和步骤拆在 6 个 `.md` 文件里让人类自己脑补 3D 空间和 PCB 走线。

## 资产更新

- 技能卡：`FA-00`、`AI-06`
- 模板／检查表：更新 [AGENTS.md](../../AGENTS.md) 与 [docs/PRD-v0.1.md](../../docs/PRD-v0.1.md) 交付标准
- 复盘：[REVIEW-0001](../reviews/REVIEW-0001-project01-design-complete.md)

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-04 | 01-fab-genome | 首次沉淀 | 人类检视体验显著改善，待在 Project 02 跨项目复用后晋级为 `validated_pattern` | — |

## 失效与替代

暂无失效记录。
