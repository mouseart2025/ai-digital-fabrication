---
id: REVIEW-0001
title: 阶段知识复盘 01｜Project 01 达成“交互式设计完成态”与方法论升级
period: 2026-12-03 至 2026-12-04
scope: Project 01（机械含羞草）从零起步到 3D+PCB 交互式设计完成态全流程
status: completed
created: 2026-12-04
---

# 阶段知识复盘 01｜从“需求”到“交互式设计完成态页面”的方法论升级

## 本轮输入

- 外部前沿调研（8 组核心资源与基准论文）：[RES-0001](../../research/RES-0001-build123d-and-mcp.md) ～ [RES-0008](../../research/RES-0008-schgen-pcbschemagen-embedgym.md)
- 内部实验与过程日志：[EXP-0102](../../experiments/EXP-0102-genome-schema-and-boundaries.md)、[Log 00](../../projects/01-fab-genome/log/log-00-ideation-and-precedents.md) ～ [Log 06](../../projects/01-fab-genome/log/log-06-pcb-design-and-bringup.md)
- 最终设计完成态交付物：[projects/01-fab-genome/guide/index.html](../../projects/01-fab-genome/guide/index.html)
- 本轮沉淀经验卡：[LSN-0001](../lessons/LSN-0001-dual-surface-delivery.md) ～ [LSN-0004](../lessons/LSN-0004-mkdocs-and-ideation-gate.md)

## 外部发生了什么变化

- 截至 2026 年 12 月，AI 数字制造在 CAD、EDA、嵌入式三线已形成共同规律：**开环直出底层文件大面积失败，而“高语义代码 + 确定性内核/编译器 + 主动激励测试”已达到 Fab Lab 原型可用水平**。

## 内部实际学到了什么

1. **人机交付面必须分层（[LSN-0001](../lessons/LSN-0001-dual-surface-delivery.md)）**：Markdown/JSON 给 Git 与 Agent，但人类检视与制造执行必须交付**单页交互式 HTML5 指南**（含 3D 实时运动与爆炸装配、2 层 PCB 分层检视、页内格式化手册、可下载 STL/SVG/KiCad 与持久化验收清单）。
2. **所有制造学科都需要“可视化 + 可下载”同源管线（[LSN-0002](../lessons/LSN-0002-code-first-cad-and-pcb-pipeline.md)）**：只交脚本或文字任务书会造成缺文件与认知黑箱；围绕同一份 `platform.json` 零依赖输出 2D SVG、3D STL、`.kicad_pcb` 与渲染图，并加件数与边距硬断言，是最低摩擦的落地方式。
3. **多变体主动激励测试极具性价比（[LSN-0003](../lessons/LSN-0003-multi-variant-active-stimulus-testing.md)）**：在零硬件成本下直接抓出了状态机迟滞逻辑的真实 bug。
4. **“需求直达设计完成态页面”的正确姿势（[LSN-0004](../lessons/LSN-0004-mkdocs-and-ideation-gate.md)）**：不能跳过人类对创意、难度分级与安全边界的拍板；最佳实践是 **「门禁 1：人工拍板创意与边界（Log 00） → AI 自主迭代交付全栈交互式设计完成态页面（guide/index.html + 全套源码/CI） → 门禁 2：人类检视并照单执行物理制造与实测回写」**。

## 能力状态变化

| 技能点 | 原状态 | 新状态 | 证据 | 批准／复核 |
|---|---|---|---|---|
| [AI-00 意图与规格](../../skills/nodes/AI-00-intent-and-spec.md) | draft / E0 | experimented / E2 | [EXP-0102](../../experiments/EXP-0102-genome-schema-and-boundaries.md) + `validate_genome.py` | 自动 CI 验证 |
| [FA-01 参数化 CAD](../../skills/nodes/FA-01-parametric-cad.md) | draft / E0 | experimented / E2 | [Log 03](../../projects/01-fab-genome/log/log-03-parametric-cad.md) + `generate_cad.py` + `generate_3d_stl.py` | 自动 CI 验证 |
| [FA-03 嵌入式编程](../../skills/nodes/FA-03-embedded-programming.md) | draft / E0 | experimented / E2 | [Log 04](../../projects/01-fab-genome/log/log-04-firmware-and-simulation.md) + `test_fsm.cpp` | 自动 CI 验证 |
| [FA-05 电路与 EDA](../../skills/nodes/FA-05-electronics-design.md) | draft / E0 | researching / E1 | [Log 06](../../projects/01-fab-genome/log/log-06-pcb-design-and-bringup.md) + `generate_pcb.py`（未实板打样，严守红线不升 E2） | 人工审阅待投板 |

## 对项目资产的影响

- **方法论升级**：将“**创意拍板 → AI 自主迭代交付 3D+PCB 交互式设计完成态页面 → 人类物理制造验证**”写入 [PRD-v0.1.md](../../docs/PRD-v0.1.md) 与 [AGENTS.md](../../AGENTS.md)，作为 Project 02（3D 打印机 PCB 模组）及后续所有项目的标准执行范式。
- **CI 门禁升级**：`.github/workflows/validate.yml` 已覆盖文档校验、Genome 校验、2D/3D CAD 生成、PCB 生成与 C++ 主动激励单元测试。

## 下一轮最小行动

1. 人类按 [guide/index.html](../../projects/01-fab-genome/guide/index.html) 检视并启动 Project 01 现场物理制造与实测验证（将 `E2` 推进至 `E3`）。
2. 启动 **Project 02（3D 打印机快换 PCB 银浆/锡膏模组）** 时，直接复用本轮沉淀的“两步法 + 交互式设计完成态页面”范式，检验 `LSN-0001`～`LSN-0004` 能否跨项目晋级为 `validated_pattern`。
