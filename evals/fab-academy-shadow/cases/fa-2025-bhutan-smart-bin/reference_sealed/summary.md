# Sealed Reference｜fa-2025-bhutan-smart-bin (HELD-OUT)

> **封存资料（锁死盲测集）**：仅用于版本升级后的盲测回归对照，严禁用于日常 Hillclimb 调参。

- **原作者**：Roshan Rai（Fab Academy 2025 · Bhutan）
- **官方归档链接**：https://fabacademy.org/2025/labs/bhutan/students/roshan-rai/Final%20project/Final%20Project%20Overall%20Summary/
- **原作者实际硬件方案**：
  - 主控：Seeed Studio XIAO ESP32-C3
  - 输入：5V 超声波传感器（15mA，装在狗鼻子处）+ 5V ToF 传感器（20mA，测桶内满溢）
  - 输出：5V 舵机（翻盖）+ 8Ω 0.5W 扬声器（装在狗嘴部）
  - 结构：ShopBot CNC 铣削主箱体 + 3D 打印独立 PCB 盒、喇叭盒、超声波鼻部支架与 ToF 支架 + 背面接线端子的自制 PCB
- **原作者过程记录中的关键集成点**：
  1. **多模块独立安装壳体与对位**：超声传感器、ToF、喇叭、PCB 均需独立 3D 打印安装座并牢靠固定在主箱体上；
  2. **防松动接线**：原作者专门在 PCB 背面加装螺旋接线端子，确保板外 4 路器件连接稳固不松脱；
  3. **5V 舵机与 3.3V 主控协同**：需关注 5V 舵机启动峰值电流对 XIAO ESP32-C3 的电压拉低（须加 470µF 储能电容与过流保护）及 5V 传感器与 3.3V IO 的电平兼容。
