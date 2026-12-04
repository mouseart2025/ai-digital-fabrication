---
id: LOG-02
title: Log 02｜规格定义、中心推杆机构尺寸与正式双变体 Genome
project: 01-fab-genome
fab_modules: [FA-16, FA-01]
ai_crosscutting: [AI-00, AI-04, AI-06]
status: published
evidence: E2
date: 2026-12-04
---

# Log 02｜规格定义、中心推杆机构尺寸与正式双变体 Genome

> **本节一句话总结：** 将 `Log 00` 选定的“机械含羞草（方案 A 木片折叶 + 方案 B 磨砂折纸莲）”转化为可计算、可自动校验的机械接口尺寸与 `v0.2` 双变体 Genome 规格，彻底替换掉早期占位样例，为 `Log 03` 的参数化 CAD 建模定下精确输入。

## 1. 本节目标与想法

- **对应 Fab Academy 模块**：`FA-16` Project Development（将概念拆解为可测量尺寸、接口与验收标准）+ `AI-00` 意图与规格。
- **核心工程目标**：确定一套**共用底座（Platform）的机械与电气接口**，让两种工艺完全不同的花冠——激光切割 3 mm 桦木片（方案 A）与半透明 1.6 mm 3D 打印折纸花瓣（方案 B）——可以免改电路、免改底座直接互换安装。

## 2. 中心直推杆机构尺寸推导（First-Principles）

为了让单颗微型舵机（SG90 / MG90S）平稳驱动 6–8 片折叶同步开合且不卡滞，所有关键尺寸按以下运动学关系锁定并写入 [platform-v0.1.json](../genomes/platform-v0.1.json)：

### 通用底座与传动接口（只读 `Platform`）

| 部件／参数 | 锁定尺寸 | 设计依据与防卡滞约束 |
|---|---|---|
| 底座外径 × 高度 | `Ø 92 mm × 58 mm` | 内部水平容纳 `60 × 45 mm` 自制 2 层 XIAO PCB、垂直舵机架、前端传感器窗与后置 USB-C 口 |
| 舵机安全转角范围 | `25° – 145°`（硬限 `15° – 165°`） | 避开舵机物理止挡，防止堵转过流 |
| 舵机摇臂半径 `R_crank` | `12.0 mm` | 转角 `120°`（`-60°` 到 `+60°`）时理论垂直行程 `2 × 12 × sin(60°) ≈ 20.8 mm`，锁定安全最大行程 **`20.0 mm`** |
| 顶部固定铰接环半径 `R_hinge` | `30.0 mm`（直径 `60 mm`） | 与底座顶盖一体 3D 打印，提供 6/8 等分铰接耳槽 |
| 中心推杆滑套半径 `R_hub` | `14.0 mm` | 中心留 `Ø 8 mm` 过线孔，让 LED 柔光核位于花冠正中不随连杆缠线 |
| 铰接销孔与间隙 | 销径 `Ø 2.0 mm`，最小间隙 `≥ 0.20 mm` | 可直接用 M2 螺丝／黄铜销或打印销轴装配，防止热胀或打印公差卡死 |
| 推杆最大角速度 | `≤ 42 deg/s`（硬限 `60 deg/s`） | 保证“害羞合拢”利落但不猛撞，“熟悉舒展”安静顺滑 |

### 正式双变体规格对比（共用同一底座 `mimosa-base-xiao-esp32s3-v02`）

| 维度 | 变体 1：方案 A｜木片含羞草（`birch-mimosa-01`） | 变体 2：方案 B｜磨砂折纸莲（`origami-lotus-02`） |
|---|---|---|
| 核心制造工艺 | 激光切割（`laser_cutting`），3.0 mm 桦木板 | 半透明 3D 打印（`3d_printing_translucent`），1.6 mm 薄壁 PETG/PLA |
| 花瓣数量与长度 | `8` 片镂空木叶，单叶长 `72 mm` | `6` 片宽幅折纸花瓣，单瓣长 `78 mm` |
| 推杆行程与开合幅 | 行程 `16.0 mm` → 开合 `65°` | 行程 `18.5 mm` → 开合 `78°` |
| 整机展开包络 | `124 × 124 × 138 mm`（≤ `160×160×150`） | `136 × 136 × 126 mm`（≤ `160×160×150`） |
| 性格与迟滞节奏 | 高谨慎（`0.80`），迟滞 `2.5 s`，恢复 `12 s`，暖琥珀光 | 更舒展好奇（`0.45`），迟滞 `1.8 s`，恢复 `6 s`，暖白柔光 |
| 4 种可观察状态 | `dormant_breath` / `observing` / `shy_closed` / `blooming` | `calm_glow` / `attentive` / `shy_tuck` / `radiant_bloom` |

## 3. AI 协作实录

| 环节 | 交给 AI 的任务与上下文 | AI 产出 | 人工审核与修改（采纳／改写／否决） |
|---|---|---|---|
| 推杆运动学推导 | 根据 SG90/MG90S 转角与 `60×45 mm` PCB 尺寸计算底座与推杆行程 | 给出 `Ø92×58 mm` 底座、`12 mm` 摇臂、`20 mm` 最大行程与 `Ø2 mm` 铰接销规格 | 采纳作为 `Log 03` 参数化建模初始基准，待试件打印后以实测公差微调 |
| Schema 升级与校验器扩展 | 将推杆行程、铰接间隙与分工艺壁厚约束加入 `genome.schema.json` 与 `validate_genome.py` | 生成 `v0.2` Schema、正式双变体 JSON 与负面超限样例，自动校验通过 | 采纳；移除早期占位样例（`rain-moss`/`sun-frond`）保持仓库干净 |

## 4. 验证与踩坑记录

- **自动化跨字段校验结果**：运行 `python3 projects/01-fab-genome/generators/validate_genome.py`：
  - `platform-v0.1.json`：`PASS`（引脚无冲突、未占用保留脚 `D6`/`D7`）
  - `genome-01-birch-mimosa.json`：`PASS`（0 违例）
  - `genome-02-origami-lotus.json`：`PASS`（0 违例）
  - `genome-invalid-example.json`：`PASS (expected rejection)`，精准拦截 **18 条违例**（新增拦截：推杆行程 `28.0 mm > 20.0 mm`、铰接间隙 `0.05 mm < 0.20 mm`、激光切割木片厚度偏差超标）。
- **尚未验证项（留待 `Log 03` 与 `Log 05`）**：推杆与花瓣内耳在极限开合角（`65°`/`78°`）下的 3D 实体干涉，需在 `Log 03` 用 `build123d` 建模后做 `clearance()` 几何校验。

## 5. 可复现源文件清单

- 通用底座平台配置：[platform-v0.1.json](../genomes/platform-v0.1.json)
- Genome Schema v0.2：[genome.schema.json](../genomes/genome.schema.json)
- 变体 1（方案 A 木片含羞草）：[genome-01-birch-mimosa.json](../genomes/genome-01-birch-mimosa.json)
- 变体 2（方案 B 磨砂折纸莲）：[genome-02-origami-lotus.json](../genomes/genome-02-origami-lotus.json)
- 负面测试样例：[genome-invalid-example.json](../genomes/genome-invalid-example.json)
- 跨字段与机械边界校验脚本：[validate_genome.py](../generators/validate_genome.py)

## 6. 本节沉淀（反哺技能树与知识库）

- **把机械硬边界写进代码校验**：把“最大推杆行程 `20 mm`”、“最小铰接间隙 `0.20 mm`”、“激光板厚 vs 3D 打印壁厚分工艺检查”前置到 JSON 校验层，能在画 CAD 之前就挡掉绝大多数低级越界参数。
