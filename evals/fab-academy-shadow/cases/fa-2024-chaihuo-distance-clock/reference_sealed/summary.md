# Sealed Reference｜fa-2024-chaihuo-distance-clock

> **封存资料**：仅在 Builder Agent 完成盲做并输出 `code_grade.json` 后，供 Diff Analyst Agent 解封对照。

- **原作者**：Jiawei Liang（Fab Academy 2024 · Chaihuo Lab）
- **官方归档链接**：https://fabacademy.org/2024/labs/chaihuo/students/jiawei-liang/projects/final-project/
- **原作者实际硬件方案**：
  - 主控：Seeed Studio XIAO ESP32-S3 Sense
  - 执行器：步进电机 + 步进驱动模块
  - 传感与时钟：超声波测距模块 + RTC 模块
  - 灯光：WS2812B NeoPixel ×4
  - 结构：CNC/激光切割亚克力面板与指针 + 3D 打印结构件与外壳背板
- **原作者过程记录中的关键难点与对照点**：
  1. **PCB 长期调试**：自制电路板在焊接后经历了较长的排查与多任务（网络校时 + LED + 定时 + 电机驱动）调试周期；
  2. **混合工艺装配公差**：亚克力表盘、指针与 3D 打印框架之间的对位与紧固公差需提前锁定；
  3. **机械回零与供电去耦**：步进电机指针需要可靠的零位参考，且 WS2812B 与电机共用供电轨时需隔离/去耦。
- **双向校验提示（Ground Truth 批判点）**：
  - 原作者选用了淘宝散件超声波模块 + 独立步进驱动，若我方方案改用 `catalog/seeed-cots/` 已核验的 Grove ToF / 毫米波 + 2.00mm 统一接插件 + 限位回零，可评估在可靠性与可复现性上是否优于原方案。
