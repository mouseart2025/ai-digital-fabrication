---
id: AI-00
title: 意图与规格（Intent & Spec）
fab_baseline: [FA-00, FA-16]
ai_crosscutting: [AI-00, AI-04, AI-08]
dependencies: []
maturity: M3
evidence: E2
status: experimented
last_verified: 2026-12-03
---

# AI-00｜意图与规格（Intent & Spec）

## 传统能力目标

把模糊的想法整理为明确的功能需求、尺寸/材料/功耗约束、BOM 预算和可测试的验收条件，避免边做边改或无法判断完成度。

## AI 可承担的具体任务

- **拆解与澄清**：把自然语言叙事拆分为可观测的形态、行为与测试指标，并显式标出缺失的硬件或安全参数。
- **结构化映射**：将需求转化为受 JSON Schema 约束的中间表示（如 `Fab Genome`），并与只读硬件底座（`platform`）解耦。
- **自动门禁检查**：运行确定性跨字段校验脚本，在进入 CAD/EDA/固件前拦截越界、引脚冲突与不可达状态。

## 所需上下文与输入

- 用户自然语言意图或叙事草案；
- 只读物理环境与硬件底座约束（[context/lab-profile.md](../../context/lab-profile.md)、[platform-v0.1.json](../../projects/01-fab-genome/genomes/platform-v0.1.json)）。

## 输出与文件格式

- 机器可读 JSON Schema（`platform.schema.json`、`genome.schema.json`）、版本化规格实例（`genome-*.json`）与自动校验报告。

## 工具链与版本

- JSON Schema Draft 2020-12 + 零依赖 Python 3 校验脚本（[validate_genome.py](../../projects/01-fab-genome/generators/validate_genome.py)）。

## 人类审核点

- 必须由人拍板安全红线（电压、电流、运动限速/限角、禁用材料）；
- 必须由人判断抽象出的受约束语法是否过度压扁原始设计意图。

## 验证方法

- 合法样例 0 违例通过 + 刻意构造的非法超限样例被精准拦截（见 [EXP-0102](../../experiments/EXP-0102-genome-schema-and-boundaries.md)）。

## 已知失败与边界

- 纯文字提示词容易让 AI 编造缺失的硬件参数或忽略状态迟滞逻辑，必须强制依赖只读 `platform` 与显式校验脚本。

## 评价指标

- 非法规格拦截率、未知参数显式暴露率、下游 CAD/固件消费同一规格时的手工特判次数。

## 关联实验与项目

- 实验：[EXP-0102（Fab Genome Schema 与跨字段安全边界校验）](../../experiments/EXP-0102-genome-schema-and-boundaries.md)
- 项目：[Fab Genome 造物基因](../../projects/01-fab-genome/experiment-plan.md)

## 来源

- 本地可复现实验：[EXP-0102](../../experiments/EXP-0102-genome-schema-and-boundaries.md)（2026-12-03）

## 下一步

开展 `EXP-0101` 测试不同自然语言叙事由 LLM 自动映射为 `genome-*.json` 的语义保真度与缺项识别率。
