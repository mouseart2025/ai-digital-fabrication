---
id: LOG-04
title: Log 04｜嵌入式固件生成、主动激励单元测试与 Wokwi 仿真配置
project: 01-fab-genome
fab_modules: [FA-03, FA-08, FA-09]
ai_crosscutting: [AI-02, AI-04, AI-05]
status: published
evidence: E2
date: 2026-12-04
---

# Log 04｜嵌入式固件生成、主动激励单元测试与 Wokwi 仿真配置

> **本节一句话总结：** 编写了从 JSON 自动生成 C++ 固件头文件的脚本，将四状态迟滞状态机抽离为平台无关核心并用本机 `clang++` 执行主动激励单元测试，当场抓出一个真实的“状态总时长误充当光照迟滞”缺陷并修复，同时补齐 PlatformIO 双变体配置与 Wokwi 仿真接线图。

## 1. 本节目标与想法

- **对应 Fab Academy 模块**：`FA-03` Embedded Programming、`FA-08` Input Devices、`FA-09` Output Devices。
- **践行前沿调研护栏**：[RES-0008（EmbedGym）](../../../research/RES-0008-schgen-pcbschemagen-embedgym.md) 证明仅看编译通过或静态串口日志会漏掉大量运行时状态机故障。因此本节将控制逻辑拆为：
  1. `genome_config.h`（由 [generate_firmware.py](../generators/generate_firmware.py) 自动生成，零手写魔数）；
  2. `mimosa_fsm.h`（纯 C++ 平台无关状态机，既跑在 ESP32-S3 上，又直接在本机跑高密度时间步进主动激励测试）；
  3. `main.cpp` + `platformio.ini` + `diagram.json`（ESP32-S3 硬件驱动与 Wokwi 云端仿真入口）。

## 2. 固件架构与双变体构建方式

- **一份固件代码、两个编译目标**：在 [platformio.ini](../firmware/platformio.ini) 中定义了 `[env:birch_mimosa]` 与 `[env:origami_lotus]`，通过编译宏 `-D VARIANT_ORIGAMI_LOTUS` 切换 `ActiveVariant()`，无需复制粘贴工程。
- **硬件安全钳位写死在代码底层**：`MimosaFsm::Step()` 在每一个 `20 ms`（50 Hz）控制周期都会强制把目标角钳位在 `[15.0°, 165.0°]`、角速度钳位在 `≤ 60.0 deg/s`、LED 亮度钳位在 `≤ 50%`。
- **结构化串口遥测**：每 `500 ms` 输出一行 JSON（含 `t_ms`、`state`、`dist_mm`、`lux`、`servo_deg`、`br_pct`），方便阶段 A 实板联调与 `pytest-embedded` 断言。

## 3. AI 协作实录

| 环节 | 交给 AI 的任务与上下文 | AI 产出 | 人工审核与修改（采纳／改写／否决） |
|---|---|---|---|
| Genome → C++ 代码生成 | 读取 `platform-v0.1.json` 与双变体 JSON 生成 `genome_config.h` | 产出 `generate_firmware.py` 与自动生成的 `genome_config.h` | 采纳，确认 XIAO ESP32-S3 引脚映射避开 `D6`/`D7` 调试口 |
| 状态机与主动激励测试 | 编写四状态迟滞 FSM 与双变体 `test_fsm.cpp` 并本机编译执行 | 首次编译即通过，但运行主动激励测试时 `origami-lotus-02` 断言失败，暴露真实迟滞 bug | 修复为独立追踪 `bright_s_` 与 `clear_s_` 持续时长后双变体全部通过 |

## 4. 验证与踩坑记录

- **真实抓出的一个嵌入式逻辑 Bug**：初版 `mimosa_fsm.h` 在 `Dormant` 状态下用 `state_elapsed_s_ >= profile_.hysteresis_s` 判断是否切入 `Observing`。当设备在黑暗中休眠满 2 秒后，只要光照瞬间闪一下（0.1 秒），`origami-lotus-02`（`hysteresis_s = 1.8 s`）就立刻误触发翻转——因为 `state_elapsed_s_` 算的是“在休眠态待了多久”，而不是“光照持续亮了多久”。
- **修复与复测结果**：改为分别累计持续光照时长 `bright_s_` 与持续安全距离时长 `clear_s_`，以 `clang++ -std=c++17 -Wall -Wextra -Werror` 编译执行 [test_fsm.cpp](../tests/test_fsm.cpp) 全部通过：
  ```text
  [FSM-TEST] PASS birch-mimosa-01    | bloom_deg=130.0 | shy_deg=25.0 | recovery=12.0s
  [FSM-TEST] PASS origami-lotus-02   | bloom_deg=145.0 | shy_deg=30.0 | recovery=6.0s
  [FSM-TEST] ALL ACTIVE-STIMULUS & SAFETY INVARIANTS PASSED.
  ```
- **物理硬件待办**：`main.cpp` 中 `ReadProximityMm()` 当前留有模拟通道挂钩供 Wokwi 演示；在阶段 A 接入真实 Grove VL53L0X ToF 传感器后替换为 I2C 读取驱动。

## 5. 可复现源文件清单

- 头文件自动生成脚本：[generate_firmware.py](../generators/generate_firmware.py)
- 自动生成的双变体配置：[genome_config.h](../firmware/include/genome_config.h)
- 四状态迟滞状态机核心：[mimosa_fsm.h](../firmware/src/mimosa_fsm.h)
- XIAO ESP32-S3 主固件：[main.cpp](../firmware/src/main.cpp)
- PlatformIO 配置：[platformio.ini](../firmware/platformio.ini)
- Wokwi 仿真配置：[wokwi.toml](../firmware/wokwi.toml)、[diagram.json](../firmware/diagram.json)
- 主动激励 C++ 单元测试：[test_fsm.cpp](../tests/test_fsm.cpp)

## 6. 本节沉淀（反哺技能树与知识库）

- **单变体测不出的边界会被第二变体测出来**：上述 `state_elapsed_s_` bug 在 `birch-mimosa-01`（迟滞 2.5 s > 测试暗期 2.0 s）上侥幸逃过，却在 `origami-lotus-02`（迟滞 1.8 s < 2.0 s）上立刻现形——说明多变体参数测试不仅验证通用性，本身也是极好的固件回归测试。
