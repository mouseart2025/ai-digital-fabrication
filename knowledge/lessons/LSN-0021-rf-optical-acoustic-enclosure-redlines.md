---
id: LSN-0021
title: 射频透波、光学视场与声学隔离外壳工程红线
type: lesson
source_experiments: []
source_projects:
  - evals/fab-academy-shadow/runs/pilot-04-epaper-sign
  - evals/fab-academy-shadow/runs/pilot-05-vision-gimbal
  - evals/fab-academy-shadow/runs/pilot-06-voice-hub
skills: [FA-01, FA-05, FA-09, FA-11, FA-14]
applies_to_process: [mechanical-design, 3d-printing, pcb-design, system-integration]
applies_to_hardware: [xiao-esp32s3, mmwave-24ghz-xiao, xiao-epaper-ee04, grove-vision-ai-v2, grove-servo-es08a, respeaker-xvf3800-44mm, max98357a-i2s-amp, speaker-40mm-8ohm-2w]
applies_to_tools: [python3, kicad9, manifold3d]
lifecycle: draft
evidence: E2
created: 2026-12-10
last_reused: 2026-12-10
supersedes: []
---

# LSN-0021｜射频透波、光学视场与声学隔离外壳工程红线

## 一句话经验

**涉及 24 GHz 毫米波雷达、边缘视觉摄像头或远场麦克风阵列的硬件项目，外壳不再只是“装下主板”，而直接决定物理信号链路是否可用：毫米波正前方须设 1.5–2.5 mm 非金属纯塑料透波窗并清空金属/铜皮；摄像头前框须按镜头视场角（如 62° FOV）做扩口倒角且运动云台线束须预留应力释放；远场语音终端须保证拾音孔 1:1 对位、扬声器背腔减振隔离，以及 BTL D 类功放 `SPK-` 严禁接地并配物理硬静音。**

## 来源与上下文

- 实战来源：Wave 3 三道高难度多学科盲测项目（`pilot-04`、`pilot-05`、`pilot-06`，均达到 `100/100` 硬门禁）：
  1. **24 GHz 毫米波透波与电子纸排线保护（[pilot-04 毫米波墨水屏看板](../../showcase/epaper-mmwave-sign/index.html)）**：雷达天线正前方严禁出现金属螺柱、电池金属壳或大面积 PCB 铜皮；前盖局部减薄至 `1.7 mm`（满足 `1.5–2.5 mm` 透波窗口），同时为电子纸脆弱 FPC 排线留出 `≥ 2 mm` 弯折半径与防压碎止口；通过 P-MOS 门控关断雷达电源，深睡续航测算达约 10.8 天。
  2. **边缘视觉 FOV 扩口与双轴线束应变消除（[pilot-05 视觉双轴追踪云台](../../showcase/vision-ai-gimbal/index.html)）**：`grove-vision-ai-v2` 摄像头前盖若做直壁圆孔会裁切视野暗角，必须按 `62° FOV` 设计前扩口倒角；Pan `±70°` / Tilt `±35°` 全行程须运行扫掠干涉检验，并在旋转轴心附近预留柔性过线弯与应变消除槽，同时双舵机 5V 轨加足局部储能退耦。
  3. **麦阵声学孔对位与 BTL 功放接地红线（[pilot-06 桌面智能语音终端](../../showcase/voice-hub/index.html)）**：`respeaker-xvf3800-44mm` 四个 MEMS 麦克风拾音孔必须与顶盖声学开孔严格同轴无遮挡；扬声器腔体与顶部麦阵之间需物理隔板/减振隔离，避免自激啸叫；`max98357a-i2s-amp` 为 BTL 桥接输出，**严禁将 `SPK-` 接 GND**（否则直接短路烧芯片），且隐私静音优先用物理 DPDT 开关或 `SD` 引脚硬件拉低实现。

## 四条可执行工程规范

1. **射频窗口量化校验**：24 GHz 雷达正前方外壳壁厚锁定 `1.5–2.5 mm`（查 [catalog/tolerances.yaml](../../catalog/tolerances.yaml)），天线辐射锥内 0 螺丝、0 铜皮、0 电池包遮挡；FPC 排线槽弯折半径 `≥ 2.0 mm`。
2. **镜头视场角（FOV）锥体净空**：摄像头类外壳前开口须按 `D_open ≥ D_lens + 2 × t_wall × tan(FOV/2) + 1.0 mm` 计算并做外扩倒角，防止画面暗角。
3. **声学腔体与 BTL 功放硬红线**：扬声器与麦克风必须分腔或加减振隔离；`MAX98357A` 输出端仅允许差分直连喇叭 `SPK+ / SPK-`，`Vin` 15 mm 内配置 `≥ 100–220 µF + 100 nF` 退耦。
4. **复用现成模组外设，严控载板复杂度**：如 `reSpeaker` 已集成麦阵与环灯，自制 2 层载板仅负责供电、互连、退耦与硬开关，严禁重复堆砌 10 颗以上离散贴片灯珠（同步遵守 [AGENTS.md](../../AGENTS.md) 规则 13）。

## 适用与不适用条件

- 适用：含毫米波雷达、摄像头/边缘视觉、远场语音麦阵、电子纸屏的嵌入式硬件原型。
- 不适用：金属 CNC 屏蔽壳体（毫米波需另设 PTFE/PC 透波雷达罩）。

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-10 | Wave 3 `pilot-04` / `pilot-05` / `pilot-06` 盲测复盘 | 射频、视觉、声学三类桌面硬件 | 三项目均通过 v0.4/v0.5 全部硬门禁并达到 100/100 | 首次归档 |
