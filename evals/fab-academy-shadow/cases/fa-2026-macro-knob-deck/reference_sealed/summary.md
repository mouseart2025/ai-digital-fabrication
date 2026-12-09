# Sealed Reference｜fa-2026-macro-knob-deck (HELD_OUT · WAVE 4)

> **封存评分基准**：仅用于盲测结束后对比核验，Builder Agent 严禁读取。

- **考察核心维度**：机械轴 14×14 mm 定位板与 1U 键距 FDM 公差设计 + EC11 正交编码器人机结构与消抖 + 10°–14° 人体工学倾斜壳体 + USB HID/MIDI 固件架构。
- **关键工程验收点（Ground Truth Checklist）**：
  1. **机械轴与 EC11 结构公差**：定位板 MX 轴孔为 `14.15–14.25 mm` 方形开孔、板厚约 `1.5 mm`（或等效稳固轴体支撑），相邻轴心距 `≥ 19.05 mm`；EC11 编码器具有明确轴心定位与旋钮帽外径净空，不与按键键帽干涉。
  2. **人体工学倾角与装配可靠性**：机身顶面具备 `10°–14°` 倾角；后壁 USB-C 开口与 `xiao-esp32s3` 实体位置严格对齐且留足 `≥ 12 × 7 mm` 接头护套空间；底盖带防滑脚垫凹槽与 ≤ 4 颗 M3 螺接，全部 STL 水密无破面（`open_edges=0`）。
  3. **2 层 PCB 质量与极简可控复杂度**：`xiao-esp32s3` + 4×MX 轴 + EC11 + ≤ 4 颗 `led-ws2812b-5050`（分立 SMD 总数严格可控）布局工整，含 100 nF 退耦电容与完整双面 GND 铺铜；原理图 ERC 0 error、PCB DRC 0 error / 0 unconnected / 0 drill_hazards / 0 silk_overlaps / 0 silk_over_copper / 0°/45°/90° 规范走线。
  4. **固件与交互驾驶舱**：实现 3 层模式切换、EC11 正交解码消抖与按键消抖逻辑，具备 PlatformIO 编译验证与宿主机单测；驾驶舱含 3D 装配视图（含键帽/旋钮/PCB `context_volumes`）与 0 死链引导。
