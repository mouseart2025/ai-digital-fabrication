---
id: LSN-0007
title: 3D 交互检视与装配诊断 UX 模式：零件目录、Ghost & Glow 与材质状态解耦
type: lesson
source_experiments: []
source_projects: [01-fab-genome]
skills: [FA-00, AI-06, AI-09]
applies_to_process: [documentation, review, assembly]
applies_to_hardware: [all]
applies_to_tools: [html5, threejs]
lifecycle: draft
evidence: E2
created: 2026-12-05
last_reused: 2026-12-05
supersedes: []
---

# LSN-0007｜3D 交互检视与装配诊断 UX 模式：零件目录、Ghost & Glow 与材质状态解耦

## 一句话经验

当硬件原型的独立零件超过 8 个时，仅有“旋转 + 爆炸滑块”不足以支持高效的工程找茬；在 `guide/index.html` 中标配**可折叠 CAD 零件目录 + Ghost & Glow 幽灵高亮 + 3D 双向点击拾取 + 微动作装配动画**，并把透视（X-Ray）与高亮的材质状态解耦，能让人类在浏览器里几分钟内精准定位每一处机械接口。

## 来源与上下文

- 来源项目：[Project 01 机械含羞草](../../projects/01-fab-genome/guide/index.html)（v0.4.3 / v0.4.9 / v0.5.0，2026-12-05）
- 触发反馈：
  1. 初版装配步骤跳过了“花瓣如何装入夹槽、销轴如何横向插入”的关键细节；
  2. 零件增多后需要一个零件清单，点击即可在 3D 装配体中精准高亮定位；
  3. 引入零件高亮功能克隆材质后，右上角“透视内部”按钮点击失效。

## 预期与实际

- 预期：给 3D 视图加爆炸滑块和透视按钮，再叠加一个零件高亮功能即可。
- 实际：
  1. 零件选中高亮时，为了不污染共享材质，对网格执行了 `mesh.material = mesh.material.clone()`；但原 `toggleXray()` 仍修改旧的共享材质变量 `matShell`，导致只要点过零件高亮，外壳透视开关就静默失效。
  2. 单纯隐藏其他零件（Isolate）会丢失空间参照系，看不出零件在整机里的相对位置；而把非选中件降至 `13%` 半透明（Ghost & Glow）同时平滑运镜聚焦，既看清细节又保留整机上下文。
- 结果类型：浏览器端 3D 交互 UX 与回归修复验证。

## 原始证据

- Git 提交：`2c65bf0`（8 步装配动画补齐横向插销与花瓣夹装微动作）→ `684258c`（v0.4.9 14 零件交互目录 + Ghost & Glow + 平滑运镜 + Three.js Raycaster 双向拾取）→ `02dc90b`（v0.5.0 永久修复 `toggleXray()` 直接驱动实时壳体材质）。
- 交付页面：[projects/01-fab-genome/guide/index.html](../../projects/01-fab-genome/guide/index.html)

## 根因与替代解释

- **根因（材质引用漂移）**：Three.js 中多个 UI 开关（X-Ray 透视、零件高亮、变体切换）各自直接篡改 `material.opacity` 或克隆新材质，缺少单一事实源的材质引用管理，导致后加的交互静默破坏既有按钮。

## 修复与复测

1. **14 零件交互式 CAD 目录**：按“外壳与结构 / 传动系统 / 花冠机构 / 电子与传感”分组，显示工艺徽章（3D 打印 / 激光切割 / 外购件）与件数；点击清单项或直接点击 3D 画布零件均可双向联动，触发 Ghost & Glow（非选中件 `opacity = 0.13`）、选中件微发光和平滑相机聚焦。
2. **微动作装配动画**：把装配动画细化到 8 步，明确演示底部 4×M3 锁底碗中盘、上壳套入、顶部 4×M3 压紧顶环、横向 `Ø2×14 mm` 钢销插入以及木片/M2 螺栓锁紧花瓣。
3. **修复透视与高亮耦合**：在 `toggleXray()` 中直接操作当前挂在 `lowerShellMesh.material` 与 `upperShellMesh.material` 上的实时材质对象，并与零件选中状态协同恢复，确保在任意交互顺序下透视按钮 100% 生效。

## 可复用规则

1. **复杂装配体标配 3D 零件目录**：凡超过 8 个零件的 `guide/index.html`，必须提供**零件目录 + Ghost & Glow（13% 幽灵透视）+ 相机聚焦 + 3D Raycaster 双向拾取**，优先于直接隐藏其他零件。
2. **装配动画必须展示“紧固方向”**：爆炸动画不能只做垂直平铺，必须演示横向销轴、侧插紧固件与螺栓的实际装入方向。
3. **Three.js 材质状态统一合成**：X-Ray 透视、零件高亮、变体切换等正交视觉状态，必须操作网格实时 `mesh.material` 或通过统一的 `applyVisualState()` 渲染状态函数合成，修改交互后必须交叉回归测试“先高亮 → 再透视 → 取消高亮 → 切换变体”。

## 适用与不适用条件

- 适用：所有采用 Three.js 构建交互式 3D 装配检视器的硬件项目指南页面。
- 不适用：纯静态图片或无需交互拆解的单件结构。

## 反模式

- **只做全局材质变量突变**：某处代码 `clone()` 了网格材质后，其他按钮仍去改旧的全局材质对象，造成按钮“点了没反应”的幽灵 bug。
- **孤立隐藏（Hard Isolate）**：选中零件时直接把其他零件 `visible = false`，审阅者瞬间丢失该零件与相邻齿轮/孔位的配合关系。

## 资产更新

- 协作契约：[AGENTS.md](../../AGENTS.md)
- 关联经验：[LSN-0001 双界面交付](LSN-0001-dual-surface-delivery.md)
- 阶段复盘：[REVIEW-0002](../reviews/REVIEW-0002-project01-mechanical-dfma-iteration.md)

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-05 | 01-fab-genome (v0.4.9–v0.5.0) | 首次沉淀 | 14 零件双向拾取与 X-Ray 交叉切换正常 | — |

## 失效与替代

暂无失效记录。
