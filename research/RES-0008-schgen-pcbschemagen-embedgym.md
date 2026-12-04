---
id: RES-0008
title: 基准论文：SchGen、PCBSchemaGen、EmbedGym 与 DS2Agent (2026)
type: paper
url: https://arxiv.org/html/2611.21845v1
owner: MSRA/UCSD & Academic Authors
source_id: SRC-EMBEDGYM
skills: [FA-03, FA-05, AI-01, AI-04, AI-05]
projects: [01-fab-genome]
version_or_commit: 2026-02 至 2026-11 四篇核心预印本
license: unknown
lifecycle: triaged
maturity: M3
evidence: E1
published: 2026-11-19
retrieved: 2026-12-03
last_verified: 2026-12-03
---

# 基准论文：SchGen、PCBSchemaGen、EmbedGym 与 DS2Agent（2026）

## 一句话价值

用量化数据划定了 AI 在原理图生成、数据手册转驱动与嵌入式运行时验证上的真实边界，直接证明“代码抽象 + 结构化数据手册 + 主动激励仿真”是防废板与防假通过的必要条件，对应 `Q-0003`、`Q-0004` 与 `Q-0006`。

## 原始来源

- **SchGen**（2026-05，MSRA / UCSD）：[arXiv:2605.30345v1](https://arxiv.org/html/2605.30345v1)
- **PCBSchemaGen**（2026-01/02）：[arXiv:2602.00510v1](https://arxiv.org/html/2602.00510v1)
- **EmbedGym**（2026-11-16）：[arXiv:2611.21845v1](https://arxiv.org/html/2611.21845v1)
- **DS2Agent**（2026-11-19）：[arXiv:2611.25774v1](https://arxiv.org/html/2611.25774v1)
- 扩展参考（端到端闭环）：[JARVIS (arXiv:2611.26503v1, 2026-11-19)](https://arxiv.org/html/2611.26503v1)
- 获取日期：2026-12-03

## 输入、输出与依赖

- 覆盖 EDA 原理图代码生成（KiCad / SKiDL / 相对坐标 DSL）、数据手册三层 MCP 建模，以及多架构虚拟时钟仿真（`avr8js` + 定制 `qemu` + `renode` + `ngspice`）。

## 外部声明（非本地结论）

- **原始 KiCad 文件生成几乎不可用**：`SchGen` 测得 `GPT-5.2` 直接生成原始 KiCad 文件仅 **10.53%** 有效、网表 Jaccard 准确率仅 **0.53%**；转为语义化相对坐标代码后，20B 微调模型 ERC 有效率达 **82.00%**、专家核验功能正确率 **60.5%**（[SchGen](https://arxiv.org/html/2605.30345v1)）。
- **知识图谱 + 局部反馈决定原理图可靠性**：`PCBSchemaGen` 将 16k Token 数据手册压缩为 300 Token 引脚角色知识图谱并结合 3 次局部反馈，使 `Gemini-3-Flash` 达到 **88.1% Pass@1**（去掉局部反馈则跌至 **64.9%**），但复杂拓扑（>100 引脚）仍有 **33%** 拓扑错误，且残留失败中 **24%–38%** 仍是引脚约束违例（[PCBSchemaGen](https://arxiv.org/html/2602.00510v1)）。
- **编译通过与被动串口日志不可信**：`EmbedGym` 在 598 个任务中发现 **19.9%** 编译通过的固件运行时失败（单板最高 **73%**），被动串口自检会误放行 **24.9%–37.6%** 故障固件；引入主动激励注入后通过率达 **89.1%**，且与真实硬件 HIL 评分一致率达 **98.3%**；同时记录了市售克隆传感器（HMC5883L）与官方数据手册行为不一致的真实案例（[EmbedGym](https://arxiv.org/html/2611.21845v1)）。
- **结构化数据手册显著降本提效**：`DS2Agent` 把数据手册编译为“知识/行为/驱动”三层 MCP 模型并分离不变手册事实与单板校准观测，在 10 个 I2C/SPI/ADC 器件上将问答准确率从 `87/100` 提至 `97/100`，驱动生成 Token 降 **72.9%**、耗时降 **96.6%**（`737.2 s → 24.86 s`）（[DS2Agent](https://arxiv.org/html/2611.25774v1)）。

## 本地观察与实物证据

未复现（外部论文证据，直接转化为本项目的工程护栏与测试要求）。

## 维护与质量信号

2026-12-03 检查：四篇论文均为 2026 年最新实证工作，结论高度一致且相互印证；`EmbedGym` 与 `DS2Agent` 公开代码仓库尚未在本次检索中确认可用。

## 限制、安全与许可风险

- `SchGen` 规模限于 SparkFun 级模块（≤39 符号），`PCBSchemaGen` 偏高压/电源模拟电路，均未覆盖高速 RF/DDR 复杂布线。

## 本地判断

- 能力成熟度：M3（在结构化上下文与主动仿真闭环下成立）
- 证据强度：E1（公开实证论文）
- 是否值得复现：将其核心方法（结构化硬件真值表、主动激励测试、区分手册事实与实测校准）直接落地到 `EXP-0104` 与 `EXP-0105`。

## 关联

- 技能卡：FA-03、FA-05、AI-01、AI-04、AI-05
- 研究问题：[Q-0003 / Q-0004 / Q-0006](../knowledge/research-queue.md)
- 实验／项目：[Fab Genome 实验方案](../projects/01-fab-genome/experiment-plan.md)（`EXP-0104`、`EXP-0105`、`EXP-0106`）
- 相关或替代资源：[RES-0002（KiCad 10）](RES-0002-kicad10-cli-and-mcp.md)、[RES-0006（Wokwi & pytest-embedded）](RES-0006-wokwi-cli-and-pytest-embedded.md)

## 下一步

在 `EXP-0104` 中强制要求固件测试包含主动输入激励（而非仅看静态串口打印），并在 `EXP-0105` 中要求所有引脚与电源树均由人工对照数据手册逐条核验。
