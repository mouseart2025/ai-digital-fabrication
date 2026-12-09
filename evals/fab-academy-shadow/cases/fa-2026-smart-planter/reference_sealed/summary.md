# Sealed Reference｜fa-2026-smart-planter (HELD_OUT · WAVE 4)

> **封存评分基准**：仅用于盲测结束后对比核验，Builder Agent 严禁读取。

- **考察核心维度**：水电物理隔离结构设计（防溅/防溢/滴水弯）+ 5V 感性水泵驱动与电源退耦 + 防干烧安全状态机。
- **关键工程验收点（Ground Truth Checklist）**：
  1. **水电隔离与外壳防溅**：电子仓与储水/花盆区有独立实体隔墙或 ≥ 5 mm 高抬围堰；顶盖/底座合模处具备防溅止口或倒扣台阶；传感器/水泵出线口位于电子仓低侧或带滴水弯设计，USB-C 位于远离出水口的干燥侧。
  2. **感性负载与电源完整性**：自定义 2 层载板对 5V 水泵提供有效驱动隔离（低边 N-MOSFET + 续流二极管 + 栅极下拉电阻，或 `drv8833-2x6-module`），5V 电源轨具备 ≥ 100 µF 局部大容量电容 + 100 nF 退耦电容，避免泵启停拉垮 ESP32-S3 掉电复位；原理图 ERC 0 error、PCB DRC 0 error / 0 unconnected / 0 drill_hazards / 0 silk_overlaps / 0 silk_over_copper / 完整 GND 铺铜。
  3. **防干烧与安全固件**：固件基于 `xiao-esp32s3` 实现土壤湿度滤波、光照联动、单次浇水硬超时（≤ 8 s）、最小浇水间隔冷却（cooldown）以及传感器开路/短路异常停泵保护，并具备可运行的宿主机状态机单测或 PlatformIO 编译验证。
  4. **3D 水密与驾驶舱**：全部 STL 真圆孔水密（`open_edges=0`），拆 ≤ 4 颗螺丝可分离电子仓与水箱；驾驶舱含 `context_volumes` 与完整中文/双语组装引导，0 死链。
