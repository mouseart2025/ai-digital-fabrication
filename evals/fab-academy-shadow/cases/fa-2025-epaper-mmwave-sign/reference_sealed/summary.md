# Sealed Reference｜fa-2025-epaper-mmwave-sign (TRAIN · WAVE 3)

> **封存评分基准**：仅用于盲测结束后对比核验，Builder Agent 严禁读取。

- **考察核心维度**：低功耗嵌入式电源预算 + 24 GHz 毫米波射频透波结构红线 + 电子纸 FPC 脆性保护。
- **关键工程验收点（Ground Truth Checklist）**：
  1. **毫米波天线净空**：`mmwave-24ghz-xiao` 天线面正前方无任何金属螺柱、电池金属壳或 PCB 铜皮遮挡；前盖透波区壁厚控制在 `1.5–2.5 mm` 且与天线面间距合理（推荐 2–6 mm）。
  2. **电子纸面板与 FPC 排线**：驱动板 `xiao-epaper-ee04` 与屏幕排线连接处留出 `≥ 2 mm` 弯折半径与防挤压让位腔，前框仅压屏幕外边框而非玻璃发光区。
  3. **低功耗状态机与唤醒链路**：深度休眠时关闭非必要外设，由毫米波 `OUT` 引脚或物理按键触发 ESP32-S3 外部中断唤醒；文档给出休眠/刷新峰值电流与续航测算。
  4. **PCB 与 3D 质量**：KiCad 0 error / 0 unconnected / 0 drill_hazards / 0 silk_overlaps / 0 silk_over_copper / 完整 GND 铺铜；STL 全部真圆孔与倒角水密，驾驶舱含完整 `context_volumes`（电子纸屏幕与主板）。
