# Sealed Reference｜fa-2025-vision-ai-gimbal (TRAIN · WAVE 3)

> **封存评分基准**：仅用于盲测结束后对比核验，Builder Agent 严禁读取。

- **考察核心维度**：双自由度旋转机构全行程零干涉 + 镜头 FOV 视场校验 + 跨旋转轴线束走线与双舵机供电去耦。
- **关键工程验收点（Ground Truth Checklist）**：
  1. **全行程干涉与重心稳定**：Pan（±60°）与 Tilt（±30°）极限姿态下，U 型叉架、镜头舱、舵机耳片与底座零穿模；底座配重/支撑半径满足最大前倾力矩不翻倒。
  2. **镜头 FOV 与通信接口**：`grove-vision-ai-v2` 镜头前开孔带扩口倒角不遮挡视场，I²C/UART 引脚与排线出口方向与 `catalog/seeed-cots/grove-vision-ai-v2.yaml` 一致。
  3. **双舵机峰值电源保护**：两颗 ES08A II 峰值堵转电流（2×650 mA）与 XIAO 350 mA 合计 ~1.65 A，PCB 必须有主干宽铜线（≥ 1.0 mm）、独立/总路 PPTC 保护与 ≥ 470 µF 储能电容。
  4. **真圆孔建模与硬门禁**：所有旋转轴孔、沉台、倒角均使用真实圆柱/圆弧布尔生成（禁止矩形网格方孔）；KiCad 0 error / 0 drill_hazards / 0 silk_overlaps / 0 silk_over_copper / 完整铺铜。
