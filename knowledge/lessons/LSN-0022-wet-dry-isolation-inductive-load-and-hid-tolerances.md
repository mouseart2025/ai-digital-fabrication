---
id: LSN-0022
title: 水电干湿分舱、感性负载防干烧保护与机械轴/旋钮人机公差规范
type: lesson
source_experiments: []
source_projects:
  - evals/fab-academy-shadow/runs/pilot-07-smart-planter
  - evals/fab-academy-shadow/runs/pilot-08-macro-knob-deck
skills: [FA-01, FA-05, FA-08, FA-11, FA-14]
applies_to_process: [mechanical-design, 3d-printing, pcb-design, embedded-programming, system-integration]
applies_to_hardware: [xiao-esp32s3, grove-light-sensor, connectors-2mm-jst-grove, led-ws2812b-5050, drv8833-2x6-module]
applies_to_tools: [python3, kicad9, platformio]
lifecycle: draft
evidence: E2
created: 2026-12-10
last_reused: 2026-12-10
supersedes: []
---

# LSN-0022｜水电干湿分舱、感性负载防干烧保护与机械轴/旋钮人机公差规范

## 一句话经验

**涉水桌面设备必须通过“物理干湿分舱 + ≥5 mm 防溢围堰 + 滴水弯 + 感性水泵续流退耦 + 硬超时防干烧状态机”五道防线保证安全；桌面机械快捷键/旋钮类人机设备必须对 MX 机械轴 14.0 mm 标称孔做 FDM 收缩补偿（14.15–14.25 mm / 1.5 mm 定位板 / ≥19.05 mm 1U 键距），并保证 10°–14° 倾角外壳与后壁 USB-C 沉孔严格对齐。**

## 来源与上下文

- 实战来源：Wave 4 两道全新锁死保留集（`held_out`）盲测项目（均一次跑通 v0.5 硬门禁拿下 `100/100`）：
  1. **水电隔离与感性水泵保护（[pilot-07 智能微气候浇花器](../../showcase/smart-planter/index.html)）**：
     - 机械侧：湿区底盘（含 `≥ 6 mm` 防溢围堰与坡向排水滴水通道）+ 前抽拉水箱 + 独立干区电子塔（4×M3 螺丝为全机唯一干湿连接面），滴水立管出水口恒低于传感器入口形成自然防虹吸滴水弯，USB-C 开口位于远离出水口的干燥后壁（`12.5 × 7.5 mm` 护套让位）。
     - 电气与固件侧：5V 微型水泵严禁 MCU GPIO 直驱，须经低边 N-MOSFET + 续流二极管（或隔离 H 桥驱动）+ 局部大容量储能与 100 nF 退耦电容；固件内置单次浇水硬超时上限（`≤ 8 s`）、冷却间隔与传感器开路/低水位防干烧联锁。
  2. **机械轴公差、EC11 编码器与倾斜人机外壳（[pilot-08 桌面旋钮快捷键/MIDI 控制台](../../showcase/macro-knob-deck/index.html)）**：
     - 机械侧：4 颗标准 MX 机械轴采用独立 `1.5 mm` 定位板，方孔补偿至 `14.15–14.25 mm`、轴心距 `≥ 19.05 mm`（1U）；EC11 编码器配滚花旋钮并校核与相邻键帽净空；整机顶面 `12°` 人体工学倾角，后壁 USB-C 沉孔与板载 `xiao-esp32s3` 实测位置严格同轴，底部预留防滑脚垫与沉头 M3 锁紧。
     - 电子与固件侧：4 路导光柱配合 `≤ 4` 颗 `led-ws2812b-5050`（严格守住分立 SMD 低复杂度红线）；EC11 正交编码器与按键配备状态机消抖及 32 项宿主机单测，支持 3 层 USB HID/MIDI 映射。

## 四条可执行工程规范

1. **涉水设备五道硬防线**：独立干/湿舱体、`≥ 5 mm` 防溢围堰、出线口低于进水/探针口的滴水弯（drip loop）、USB-C 背离出水侧、拆 `≤ 4` 颗螺丝可分离清洗水箱。
2. **感性负载隔离与软硬双保护**：水泵/电磁阀/直流电机必须加续流二极管与 `≥ 100 µF + 100 nF` 局部电源退耦；固件必须设不可绕过的硬超时上限与异常断线停机态。
3. **MX 机械轴与 EC11 编码器标准公差**：FDM 打印 MX 轴定位板开孔取 `14.15–14.25 mm`、板厚 `1.5 mm`、中心距 `≥ 19.05 mm`；EC11 需预留防转槽及旋钮外径净空，且固件必须实现四倍频/状态机正交消抖。
4. **斜角壳体接口对齐校验**：凡采用 `10°–14°` 倾角面板的桌面设备，USB-C / 开关开孔坐标必须由 `constraints.yaml` 与旋转矩阵同源推导，禁止手工拍脑袋估算后壁开口高度。

## 适用与不适用条件

- 适用：桌面自动浇花/加湿/液位监测等微涉水硬件，以及自定义宏键盘、旋钮控制台、MIDI 控制器等桌面 HID 交互设备。
- 不适用：IP67 长期水下浸泡设备（需 O 型圈压缩沟槽与灌封胶工艺）或高压交流水泵。

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-10 | Wave 4 `pilot-07` 与 `pilot-08` 保留集盲测 | 涉水桌面浇花器 & 12° 倾斜旋钮控制台 | 两项目均首轮通过 v0.5 硬门禁并获 100/100 | 首次归档 |
