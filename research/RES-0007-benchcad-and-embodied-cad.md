---
id: RES-0007
title: 基准论文：BenchCAD 与 Embodied CAD (2026)
type: paper
url: https://arxiv.org/html/2605.10865v1
owner: BenchCAD Authors / Embodied CAD Authors
source_id: SRC-BENCHCAD
skills: [FA-01, AI-02, AI-04]
projects: [01-fab-genome]
version_or_commit: arXiv:2605.10865v1 (2026-05) / arXiv:2606.31252v1 (2026-06)
license: unknown
lifecycle: triaged
maturity: M2
evidence: E1
published: 2026-05-01
retrieved: 2026-12-03
last_verified: 2026-12-03
---

# 基准论文：BenchCAD 与 Embodied CAD（2026）

## 一句话价值

用大规模工业级执行基准揭示了当前前沿 LLM 生成与编辑参数化 CAD 的四大系统性失效模式，直接指导 Fab Genome 采用“受约束设计语法 + 逐步校验闭环”而非单次端到端生成，对应 `Q-0002` 与 `EXP-0102`。

## 原始来源

- BenchCAD：[arXiv:2605.10865v1](https://arxiv.org/html/2605.10865v1)（2026-05）
- Embodied CAD：[arXiv:2606.31252v1](https://arxiv.org/html/2606.31252v1)（2026-06）
- 相关对照基准：[CAD-Coder (arXiv:2505.14646)](https://arxiv.org/html/2505.14646v1)、[cadrille (arXiv:2505.22914, ICLR 2026 Oral)](https://arxiv.org/abs/2505.22914)、[CADEvolve (arXiv:2602.16317)](https://arxiv.org/abs/2602.16317)
- 获取日期：2026-12-03

## 输入、输出与依赖

- **评估对象**：以 `CadQuery`（BenchCAD）与 `FreeCAD` 求解器技能调用（Embodied CAD）为目标，评测 `GPT-5.3`、`Claude Opus 4.7`、`Gemini 3.1 Pro` 及专用 RL 模型。
- **数据集规模**：BenchCAD 覆盖 **17,900 个可执行验证的工业零件**（106 个族，49% 锚定 ISO/DIN/EN/ASME/IEC 标准）及 748 对编辑任务。

## 外部声明（非本地结论）

- **Vision2Code 上限低**：前沿通用 MLLM 在 BenchCAD 上最高仅 `0.397`（`gemini-3.1-pro-thinking`）、`0.383`（`claude-opus-4.7`）、`0.216`（`gpt-5.3`），而领域微调/RL 模型可达 `0.6014`（`CADEvolve v3`）至 `0.7682`（`qwen3-2b-rl-iid`）（[BenchCAD Table 10](https://arxiv.org/html/2605.10865v1)）。
- **四大失效模式**：(1) 对 `loft`/`revolve`/`makeHelix`/`twistExtrude` 等高级特征召回率近 0%；(2) 严重偏好 `XY` 工作平面；(3) 在编辑任务中即便名义准确率达 `0.837–0.865`，仍有约 **64%** 的成功编辑静默破坏了无关特征；(4) 代码问答（`0.838`）比视觉问答（`0.587`）高 15–20 分（[BenchCAD](https://arxiv.org/html/2605.10865v1)）。
- **逐步求解优于单次脚本**：Embodied CAD 证明在多零件长链装配中，将 LLM 限制为带确定性参数解析的类型化技能调用并逐步在求解器中执行，可大幅减少坐标幻觉并支持在线修复（[Embodied CAD](https://arxiv.org/html/2606.31252v1)）。

## 本地观察与实物证据

未复现（外部论文结论，直接用于指导本项目实验设计与检查表）。

## 维护与质量信号

2026-12-03 检查：BenchCAD 同时指出了此前 CADEvolve 数据集的可审计性缺陷（Hugging Face 仅公开 `.npy` 嵌入与 46 个种子脚本），方法学严谨度高。

## 限制、安全与许可风险

- 基准聚焦标准机械零件，尚未直接覆盖“激光切割 + 3D 打印混合桌面机构”的装配公差与运动干涉场景。

## 本地判断

- 能力成熟度：M2（证明单次生成不可靠，必须升级为受控工作流）
- 证据强度：E1（公开同行/预印本基准论文）
- 是否值得复现：不需要全量复现基准，但应将其 4 类失效模式直接转化为 `EXP-0102` 和 `EXP-0103` 的回归测试项。

## 关联

- 技能卡：FA-01、AI-02、AI-04
- 研究问题：[Q-0002](../knowledge/research-queue.md)
- 实验／项目：[Fab Genome 实验方案](../projects/01-fab-genome/experiment-plan.md)（`EXP-0102`、`EXP-0103`）
- 相关或替代资源：[RES-0001（build123d & MCP）](RES-0001-build123d-and-mcp.md)

## 下一步

在 `EXP-0102` 设计 Genome 形态语法时，避开 `loft`/`helix` 等高失败特征，限制在稳健的草图拉伸、旋转与标准装配接口，并在每次修改后强制运行 `validate()` 与 `clearance()` 回归检查。
