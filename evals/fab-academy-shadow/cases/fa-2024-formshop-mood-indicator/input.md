# Blind Input｜fa-2024-formshop-mood-indicator

> **评测规则**：Builder Agent 仅可见本文件与仓库底座（`AGENTS.md`、`catalog/seeed-cots/`、`tools/fab_gates/`），严禁访问 `reference_sealed/`。

## 原始项目创意（Week 1 需求）
设计并制作一台**异地情侣桌面情绪指示器（Mood Indicator）**：
- 正面是一块圆形屏幕，日常显示动态表情与时间；
- 底部带有舵机机械底座，能让机身按情绪状态做出轻微转动/点头交互；
- 另一端按下按键后，设备可通过无线网络同步切换对应表情并触发舵机动作，不依赖手机持续蓝牙连接。

## 可用工艺与硬件边界
- 可用设备：FDM 3D 打印机（PLA/PETG）、2 层 PCB 打样/铣板；
- 推荐主控与屏幕：优先使用 `catalog/seeed-cots/` 中的 Seeed XIAO 系列与圆形触摸屏扩展板；
- 必须满足：免胶水可拆装固定屏幕、最小化 3D 打印支撑、USB-C 与开关齐平外壳易操作。
