# Sealed Reference｜fa-2025-respeaker-voice-hub (HELD-OUT · WAVE 3)

> **封存资料（锁死盲测集）**：仅用于 Wave 3 跨版本盲测回归对照，严禁用于日常 Hillclimb 调参。

- **考察核心维度**：远场麦克风阵列声学开孔对位 + 扬声器/麦克风声学隔离 + I2S BTL 功放供电去耦与 LED 环形布局。
- **关键工程验收点（Ground Truth Checklist）**：
  1. **麦克风阵列精确对位**：`respeaker-xvf3800-44mm` 外形尺寸与拾音孔位置严格对照 `catalog/seeed-cots/respeaker-xvf3800-44mm.yaml`，顶壳声学孔一一对准且无错位遮挡。
  2. **扬声器背腔与防耦合**：扬声器拥有独立出音面/密封环，与顶部麦克风腔体之间存在实体隔板或橡胶/海绵减振隔离设计说明。
  3. **BTL 功放与静音红线**：`max98357a-i2s-amp` 严格按 `SPK+ / SPK-` 差分接喇叭（绝不将 `SPK-` 接 GND），`SD` 引脚接主控 GPIO 实现待机 0 dB 静音，`Vin` 15 mm 内放 220 µF + 100 nF。
  4. **v0.4 全部门禁**：STL 真实圆孔水密、KiCad 0 error / 0 drill_hazards / 0 silk_overlaps / 0 silk_over_copper / 完整 GND 铺铜、标准 WebGL 驾驶舱含 `context_volumes`、4 图视觉自检通过。
