---
id: LSN-0003
title: 平台无关状态机 + 多变体主动激励单测可提前拦截嵌入式逻辑 Bug
type: lesson
source_experiments: []
source_projects: [01-fab-genome]
skills: [FA-03, AI-04, AI-05]
applies_to_process: [embedded, simulation]
applies_to_hardware: [xiao-esp32s3]
applies_to_tools: [clang++, platformio, wokwi]
lifecycle: draft
evidence: E2
created: 2026-12-04
last_reused: 2026-12-04
supersedes: []
---

# LSN-0003｜平台无关状态机 + 多变体主动激励单测可提前拦截嵌入式逻辑 Bug

## 一句话经验

将嵌入式核心状态机抽离为无 Arduino/ESP32 依赖的纯 C++ 头文件，并在本机用 `clang++`/`g++` 对多个变体参数运行主动时间步进激励测试，可以零硬件成本抓出“编译通过但运行时误触发”的隐性状态机缺陷。

## 来源与上下文

- 来源项目：[Log 04](../../projects/01-fab-genome/log/log-04-firmware-and-simulation.md)
- 原始证据：[mimosa_fsm.h](../../projects/01-fab-genome/firmware/src/mimosa_fsm.h)、[test_fsm.cpp](../../projects/01-fab-genome/tests/test_fsm.cpp)

## 预期与实际

- 预期：状态机逻辑简单，编译通过即可烧录测试。
- 实际：首次运行主动激励测试时，`birch-mimosa-01`（迟滞 `2.5 s`）侥幸通过，但第二变体 `origami-lotus-02`（迟滞 `1.8 s`）在第 39 行断言失败——暴露出初版代码误用“休眠总时长 `state_elapsed_s_`”代替“持续光照时长 `bright_s_`”的真实逻辑 bug。
- 结果类型：本机主机端 C++ 主动激励测试（已接入 GitHub Actions CI）。

## 原始证据

- 测试代码：[test_fsm.cpp](../../projects/01-fab-genome/tests/test_fsm.cpp)
- 修复后执行日志见 [Log 04](../../projects/01-fab-genome/log/log-04-firmware-and-simulation.md) 第 4 节。

## 根因与替代解释

- **根因**：AI 编写状态机时习惯复用单一 `state_elapsed_s_` 计时器，在边界参数（迟滞时间 < 测试暗期时长）下会瞬间误触发。

## 修复与复测

- 拆分为独立条件持续计时器 `bright_s_`、`dark_s_`、`dwell_s_`、`clear_s_`，并在 `clang++ -std=c++17 -Wall -Wextra -Werror` 下双变体全绿通过。

## 可复用规则

1. 固件逻辑必须与硬件驱动（`Wire`/`Servo`/`NeoPixel`）解耦，抽离为可在本机直接编译的纯 C/C++ 核心。
2. 每次提交 CI 必须运行包含多组边界参数的主动激励测试，并逐 tick 断言硬件安全硬限位（最大角度、最大角速度、最大亮度）。

## 适用与不适用条件

- 适用：所有含状态机、迟滞、定时或安全限幅的 MCU 固件。
- 不适用：底层外设 DMA/中断时序缺陷（仍需 Wokwi/逻辑分析仪/实板验证）。

## 反模式

- **只看编译通过与空闲串口打印**：直接印证 [RES-0008（EmbedGym）](../../research/RES-0008-schgen-pcbschemagen-embedgym.md) 的警告，会放行约 20%–38% 的运行时逻辑错误。

## 资产更新

- 技能卡：[FA-03](../../skills/nodes/FA-03-embedded-programming.md)（已升至 `E2`）
- CI 门禁：`.github/workflows/validate.yml`

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-04 | 01-fab-genome | 首次沉淀 | 实际拦截 1 个真实迟滞逻辑 bug | — |

## 失效与替代

暂无失效记录。
