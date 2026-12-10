---
id: LSN-0027
title: 渐进式活驾驶舱（v1.4）、Stage 1 多外观方案对比与分会话上下文治理
type: pattern
source_experiments: []
source_projects:
  - projects/01-fab-genome/guide/index.html
skills:
  - FA-01-project-management
  - FA-02-cad
  - FA-15-system-integration
applies_to_process:
  - system-integration
  - 3d-printing
  - documentation
applies_to_hardware:
  - xiao-esp32s3
applies_to_tools:
  - fab-cockpit
lifecycle: draft
evidence: E2
created: 2026-12-10
last_reused: 2026-12-10
supersedes: []
---

# LSN-0027｜渐进式活驾驶舱（v1.4）、Stage 1 多外观方案对比与分会话上下文治理

## 一句话经验

不要把驾驶舱留到 Stage 5 才编译，也不要让单个会话一杆插到底：从 **Stage 0 聊完需求即编译活驾驶舱骨架**、在 **Stage 1 提供 2–3 套风格化工业设计外观方案对比**、在 **Stage 2/3/4 逐块点亮 3D/PCB/固件** 并允许跨阶段新开会话接力，既能让用户第一时间建立直观预期，又能把单会话上下文压缩死循环降到接近零。

## 来源与上下文

- 触发动因 1：`pilot-10-geared-desk-lamp`（齿轮台灯）在单会话跑完 33 KB 机械脚本后进入电子阶段，反复触发上下文压缩与超时断连（73 分钟卡死在 454 行裸 `build_pcb.py`）。
- 触发动因 2：`test3`（WorkBuddy + MiniMax M4）冷启动原型在 Stage 1 主动给出了 2 套风格迥异的外观渲染图（奶油极简旋钮款 vs 番茄叶柄旋钮款），极大提升了用户决策体验。
- 设计师审图需求：硬件设计师与工程师习惯在深色暗房模式（Studio Dark）下审视 3D 模型与蓝图，需要一键明暗双主题切换。

## 预期与实际

- **旧版行为（v1.3）**：`build_cockpit.py` 强制要求存在 `pcb.fcu_svg` 否则抛 `ValueError`，导致用户在整个设计前半程看不到任何可视化驾驶舱，只能面对大段文字与代码；且驾驶舱只有浅色纸感主题。
- **新版升级（v1.4 / 底座 v0.7.0）**：`build_cockpit.py` 支持零 STL / 零 PCB 渐进编译，自动渲染 **6 阶段进度条（S0–S5）**、**Stage 0 PRD 摘要卡片**、**Stage 1 外观方案对比画廊（离线 base64 嵌入 PNG/JPG/SVG）**、待点亮模块占位卡，以及 **☀ 浅色图纸 / 🌙 深色暗房** 一键切换（联动 WebGL 视口背景与网格配色）。
- **结果性质**：引擎代码改造 + Stage 1 零 STL/PCB 渐进编译实测 + 7 个陈列馆驾驶舱全量回归编译（`E2`）。

## 原始证据

- `tools/fab_cockpit/build_cockpit.py`（v1.4）实测对仅含 `stage: 1`、`prd_summary`、`concept_options`（嵌入真实渲染图 PNG）且 `parts: []` / `pcb: {}` 的最小清单零报错编译出完整离线 HTML。
- 全部 7 个 `showcase/*/index.html` 同步升级至 v1.4（明暗双主题 + 6 阶段完成态进度条），`validate_repo.py` 0 错误。

## 根因与替代解释

- **为什么单会话容易卡死**：全栈硬件任务横跨机械、电子、固件与前端，单会话累计读入规范与代码极易超过上下文甜点区；一旦触发压缩，模型重读文件并重写长脚本就会触发超时。
- **为什么渐进式驾驶舱能同时解决 UX 与工程问题**：每阶段产出的磁盘文件（`prd.md`、`genome.json`、`design/exports/`、`electronics/pcb/`）加 `guide/index.html` 既是给人看的“进度锚点”，也是给下一个干净会话的“检查点（Checkpoint）”。

## 修复与复测

1. 升级 `tools/fab_cockpit/build_cockpit.py` 至 v1.4（明暗双主题、Stage 0–5 进度条、`prd_summary`、`concept_options` 离线嵌图、无 STL/PCB 优雅占位）。
2. 同步更新 `tools/fab_cockpit/cockpit_i18n.py` 与 `tools/fab_cockpit/manifest-schema.md`。
3. 升级 `AGENTS.md` 第 0 节，将「Stage 0 出骨架驾驶舱」「Stage 1 出 2–3 套外观风格方案」「跨阶段换新会话接力」写入标准 6 阶段工作流。

## 可复用规则

1. **首轮即见驾驶舱**：Stage 0 锁定 `prd.md` 后，立即生成初版 `guide/cockpit-manifest.json`（`stage: 0` + `prd_summary`）并运行 `build_cockpit.py`，让用户在浏览器里看到项目框架与路线图。
2. **Stage 1 多外观选项**：在写第一行 CAD 代码前，必须通过 `concept_options` 提供 **2–3 套风格有区分度的外观方案**（优先渲染图，无生图能力时用 SVG 轮廓对比 + 打印时间/优缺点权衡），等用户拍板后再锁参建模。
3. **分阶段轻量接力**：每通过一个大阶段（尤其是 Stage 2 机械 DFM 通过后、Stage 3 PCB DRC 通过后），刷新一次 `guide/index.html`，并鼓励新开干净会话基于磁盘文件接力下一阶段，禁止单会话硬扛上下文压缩。

## 适用与不适用条件

- **适用**：所有人类与 AI 协同的新建硬件原型项目、创客教学课堂演示与多轮迭代项目。
- **不适用**：全自动无人值守单步盲测（盲测仍可直接输出 `stage: 5` 完整清单）。

## 反模式

- 聊完一句话就一杆插到底输出全部 STL + PCB + 固件，用户全程盲等、一旦跑偏全部返工。
- Stage 1 只画一个干巴巴的工程长方体让用户确认，缺少工业设计风格选择。
- 明知上下文已多次压缩断连，仍在同一个会话里反复重写 400+ 行脚本。

## 资产更新

- 驾驶舱引擎：[tools/fab_cockpit/build_cockpit.py](../../tools/fab_cockpit/build_cockpit.py)、[cockpit_i18n.py](../../tools/fab_cockpit/cockpit_i18n.py)、[manifest-schema.md](../../tools/fab_cockpit/manifest-schema.md)
- 协作契约：[AGENTS.md](../../AGENTS.md) 第 0 节

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-10 | Stage 1 渐进式测试 + 7 个 Showcase 全量重编 | 零 STL/PCB 骨架与全量交付双模式 | 全部编译通过，明暗双主题与离线嵌图生效 | 确立 v0.7.0 渐进式活驾驶舱工作流 |

## 失效与替代

暂无失效项。
