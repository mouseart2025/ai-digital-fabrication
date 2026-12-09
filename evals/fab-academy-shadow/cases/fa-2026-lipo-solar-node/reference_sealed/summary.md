# Sealed Reference｜fa-2026-lipo-solar-node (HELD_OUT · WAVE 5)

> **封存评分基准**：仅用于盲测结束后对比核验，Builder Agent 严禁读取。

- **考察核心维度**：锂电池物理安全隔离与电源路径保护 + 百叶箱防斜雨通风几何 + v0.6 严格 2-流形 DFM 与 SIL 低功耗状态机实测。
- **关键工程验收点（Ground Truth Checklist）**：
  1. **锂电池安全与电源完整性**：独立防穿刺电池仓（M3 螺柱与电芯之间有实体隔墙）；2 层载板具备太阳能防反灌二极管、JST-PH 极性丝印、电池分压 ADC 监测与过放休眠阈值保护。
  2. **百叶防雨与自然通风**：≥ 3 层下斜百叶罩遮挡太阳直射并允许空气对流，电子仓具防溅止口且出线带滴水弯。
  3. **v0.6 硬门禁全绿**：全部 STL `open_edges=0`、`non_manifold_edges=0`、`winding_mismatches=0`、`signed_volume > 0`；KiCad 9 ERC 0 / PCB DRC 0/0 / 完整 GND 铺铜；C++ SIL 宿主机单测经本机 `clang++/g++` 真实编译并执行 PASS（验证欠压保护与休眠唤醒周期）。
