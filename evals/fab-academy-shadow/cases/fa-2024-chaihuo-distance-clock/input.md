# Blind Input｜fa-2024-chaihuo-distance-clock

> **评测规则**：Builder Agent 仅可见本文件与仓库底座（`AGENTS.md`、`catalog/seeed-cots/`、`tools/fab_gates/`），严禁访问 `reference_sealed/`。

## 原始项目创意（Week 1 需求）
设计并制作一台**距离感应机械指针时钟**：
- 根据人离时钟的距离，自动切换指针所指示的时间维度（例如远距显示小时/分钟，靠近时切换为秒或十分之一秒）；
- 配备 LED 环/灯效，灯光闪烁或流动频率随指针运动速度动态加快；
- 适合放在桌面或墙面展示，支持长期插电稳定运行。

## 可用工艺与硬件边界
- 可用设备：FDM 3D 打印机、激光切割机（亚克力/木板）、2 层 PCB 打样/铣板；
- 推荐主控：优先使用 `catalog/seeed-cots/` 中的 Seeed XIAO 系列与标准外设；
- 必须满足：结构可拆装维护、指针能可靠回零定位、供电与走线安全稳定。
