# Blind Input｜fa-2026-geared-desk-lamp

> **评测规则**：本案例属于 **Wave 5 高难盲测保留集（held_out · v0.6）**。Builder Agent 仅可见本文件与仓库底座，严禁访问 `reference_sealed/`。

## 原始项目创意（Week 1 需求）
设计并制作一台**齿轮传动自动调角桌面护眼灯（Geared Motorized Articulated Desk Lamp）**：
- 通过桌面环境光传感器（`grove-light-sensor`）或手势/按键指令，由 **N20 蜗轮减速电机（`motor-1218-n20-worm`）+ 外啮合直齿轮副**驱动灯臂在 `0°–60°` 范围内平稳俯仰调角，并实现断电机械自锁不垂头；
- 灯臂两端配备**机械限位/霍尔回零传感器（`hall-sensor-ss49e-to92`）**，开机自动回零，严禁齿轮撞死堵转；
- 灯头采用 5V LED 照明模组（通过 MOSFET PWM 无级调光，支持 USB-C 5V 2A 供电），外观稳重，拆 ≤ 4 颗 M3 螺丝即可检修齿轮箱与主控板。

## 可用工艺与硬件边界
- 可用设备：FDM 3D 打印（底座、齿轮箱、渐开线/直齿轮副、灯臂与灯头，M3 螺接免胶水）+ 2 层 PCB 打样（1.6 mm / 1 oz）；
- 推荐器件：优先使用 `catalog/seeed-cots/` 中的 `xiao-esp32s3`、`motor-1218-n20-worm`、`drv8833-2x6-module`、`hall-sensor-ss49e-to92`、`grove-light-sensor`、`connectors-2mm-jst-grove`；
- 必须满足（Wave 5 硬考纲）：
  1. **齿轮中心距与回零限位包络**：明确齿轮模数（建议 `m ≥ 1.0 mm`）、齿数、理论中心距与 FDM 啮合侧隙（`+0.15~0.25 mm`）；霍尔/限位触发点须早于机械硬止挡 `1–2 mm`；
  2. **过关节走线与大电流调光保护**：灯头 LED 电源线须经关节轴心空心通道或预留弯曲余量槽走线（严禁运动中拉断/夹伤）；2 层载板对 `drv8833-2x6-module` 与 LED MOSFET 均做电源退耦与过流保护，明确 5V/2A 功耗预算与散热说明；
  3. **v0.6 严格 DFM + SIL 固件校验**：全部 STL 满足严格 2-流形（`open_edges=0` 且 `non_manifold_edges=0` 且法线朝外）、KiCad 9 ERC/DRC 0 错，并交付可在本机直接编译运行的 C++ SIL 回零/限位/堵转超时保护状态机单测。
