---
id: EXP-0102
title: Fab Genome Schema v0.1、设计语法与跨字段安全边界校验
project: 01-fab-genome
skills: [AI-00, AI-02, AI-04, FA-01, FA-16]
status: passed
reproduction_status: self-reproduced
date: 2026-12-03
evidence_before: E0
evidence_after: E2
---

# EXP-0102｜Fab Genome Schema v0.1、设计语法与跨字段安全边界校验

## 假设与通过条件

**假设：** 将只读硬件底座（`platform`）与单变体基因（`genome`）拆分为两层 JSON Schema，并配套零外部依赖的跨字段校验器，可以在生成 CAD/固件之前自动拦截超包络、薄壁、超速、超亮、未注册传感器通道、不足双输入及孤立状态等非法组合，同时允许两个可区分变体共享同一硬件底座。

**通过条件：**
1. `platform-v0.1.json` 通过引脚冲突与保留引脚校验。
2. 两个叙事与形态均不同的合法变体（`birch-mimosa-01`、`origami-lotus-02`）均 0 违例通过。
3. 刻意构造的非法超限样例（`invalid-overload-99`）被自动拦截并输出逐条精确错误原因。

## 环境与版本

- 操作系统与运行时：macOS + Python 3（仅使用标准库 `json`/`pathlib`/`collections`，零第三方依赖）
- 关联基线：[context/lab-profile.md](../context/lab-profile.md)

## 输入与传统基线参考

- **输入资产**：
  - [platform.schema.json](../projects/01-fab-genome/genomes/platform.schema.json)
  - [platform-v0.1.json](../projects/01-fab-genome/genomes/platform-v0.1.json)
  - [genome.schema.json](../projects/01-fab-genome/genomes/genome.schema.json)
  - [genome-01-birch-mimosa.json](../projects/01-fab-genome/genomes/genome-01-birch-mimosa.json)
  - [genome-02-origami-lotus.json](../projects/01-fab-genome/genomes/genome-02-origami-lotus.json)
  - [genome-invalid-example.json](../projects/01-fab-genome/genomes/genome-invalid-example.json)
  - 校验器：[validate_genome.py](../projects/01-fab-genome/generators/validate_genome.py)
- **传统基线参考**：传统 Fab Academy 项目通常靠人工在文字笔记、CAD 参数表和 Arduino 代码之间手动对齐尺寸、引脚与限位，平均需要 1–2 小时人工核对，且第二个变体往往通过复制粘贴工程改参数完成，极易遗漏边界条件。

## 执行记录

1. 设计 `platform` 与 `genome` 两层 JSON Schema（Draft 2020-12），将 XIAO ESP32-S3 引脚、保留脚（`D6`/`D7`）、PCB 外形尺寸、切割/打印床包络及舵机限角/限速/LED 亮度上限固化在只读 `platform` 层。
2. 基于两条不同叙事编写 `genome-01-birch-mimosa.json`（`layered_spine` 9 片层，谨慎退缩型）与 `genome-02-origami-lotus.json`（`radial_fins` 12 辐射片，活泼追光型），以及包含 16 处越界/断链缺陷的 `genome-invalid-example.json`。
3. 编写零依赖校验脚本 `validate_genome.py`，覆盖结构校验、包络与壁厚检查、安全限位检查、双输入通道检查与 BFS 状态可达性检查。
4. 本地执行 `python3 projects/01-fab-genome/generators/validate_genome.py`（退出码 `0`）。

## 产物

- Schema 与样例目录：[projects/01-fab-genome/genomes/](../projects/01-fab-genome/genomes/platform-v0.1.json)
- 校验脚本：[validate_genome.py](../projects/01-fab-genome/generators/validate_genome.py)

## 结果

- **数字验证**：全部通过（退出码 `0`）：
  - `platform-v0.1.json`：`PASS`
  - `genome-01-birch-mimosa.json`：`PASS`（0 violation）
  - `genome-02-origami-lotus.json`：`PASS`（0 violation）
  - `genome-invalid-example.json`：`PASS (expected rejection)`，精准拦截 **16 条违例**（X/Z 超包络、最小壁厚不足、迟滞过短、状态数不足 4 个、舵机角度与速度超限、LED 亮度超限、引用不存在的传感器通道 `in_nonexistent_sensor`、仅使用 1 个有效输入通道、存在不可达孤立状态 `orphan_state`、连续运行时长与可观察测试项不足）。
- **实物验证**：未进入实物阶段（本实验为纯数字语法与门禁验证）。
- **一次通过率**：100%（首次运行即按预期通过合法样例并拦截全部 16 处非法构造）。
- **人工干预与返工**：0 次代码返工；硬件实测值（实测板厚、kerf、库存 SKU）仍需 G0 人工确认后替换 `platform-v0.1.json` 中的候选值。

## 失败与恢复

本次数字实验未发生运行失败。已识别的潜在边界限制：`morphology.form_family` 首版限定为 3 种离散拓扑（`radial_fins`、`layered_spine`、`folding_petals`），可能限制超出这三类的叙事表达，后续需在 `EXP-0101` 记录被语法拒绝的创意案例。

## 人类不可替代的核心判断力

1. **定义不可妥协的安全红线与硬件底座边界**：AI 可以提出参数范围，但必须由人决定舵机最高角速度、LED 电流/亮度上限、保留引脚与是否引入锂电池等安全取舍。
2. **判断语法是否过度吞没创意**：校验器只能保证“合法可造”，无法判断 3 种 `form_family` 是否把原本有趣的叙事压扁成了同质模板。

## 结论

- **能力成熟度**：M3（AI 生成结构化规格 + 确定性跨字段校验门禁）
- **证据强度**：E2（零依赖脚本可随时在任意 Python 3 环境复现）
- **可复现性**：高（单条命令 `python3 projects/01-fab-genome/generators/validate_genome.py` 即可复现）
- **适用边界**：仅验证了 JSON 语义层与数值边界，尚未验证下游 Code-CAD 几何干涉与实物公差。

## 下一步

1. 在 `EXP-0103` 中将 `genome-01-birch-mimosa.json` 与 `genome-02-origami-lotus.json` 接入 `build123d` 参数化生成器，验证同一校验通过的 Genome 能否无干涉导出 `STEP`/`3MF` 与 `DXF`/`SVG`。
2. 在 G0 现场盘点后，将 `platform-v0.1.json` 的 `status` 从 `proposed-g0-candidate` 冻结为 `frozen-g1`。
