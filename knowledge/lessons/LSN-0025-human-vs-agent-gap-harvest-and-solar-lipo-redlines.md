---
id: LSN-0025
title: 人机对标收益管线与太阳能锂电户外节点硬红线
type: pattern
source_experiments: []
source_projects:
  - evals/fab-academy-shadow/cases/fa-2024-formshop-mood-indicator/reference_sealed/summary.md
  - evals/fab-academy-shadow/cases/fa-2024-chaihuo-distance-clock/reference_sealed/summary.md
  - evals/fab-academy-shadow/cases/fa-2025-bhutan-smart-bin/reference_sealed/summary.md
  - evals/fab-academy-shadow/cases/fa-2026-lipo-solar-node/reference_sealed/summary.md
skills:
  - FA-02-cad
  - FA-06-electronics-design
  - FA-08-embedded-programming
  - FA-15-system-integration
applies_to_process:
  - 3d-printing
  - pcb-design
  - embedded
  - system-integration
applies_to_hardware:
  - xiao-esp32s3
  - grove-bme280
  - lipo-18650
  - solar-5v
applies_to_tools:
  - kicad-cli
  - dfm-gate
  - run-diff-audit
lifecycle: draft
evidence: E2
created: 2026-12-10
last_reused: 2026-12-10
supersedes: []
---

# LSN-0025｜人机对标收益管线与太阳能锂电户外节点硬红线

## 一句话经验

每轮盲测必须在 `code_grade.json` 落盘后再解封 `reference_sealed/summary.md` 做四象限对标（杜绝“只拿满分不收人类物理经验”）；同时在太阳能锂电户外节点中，必须把**防穿刺独立电池仓 + 肖特基/P-MOSFET 电源路径切换 + 高阻低静态分压 + 滴水弯/斜百叶**设为不可妥协的工程红线。

## 来源与上下文

- 复盘总报告：[REVIEW-0005｜Agent vs. 人类作者首次系统对标复盘](../reviews/REVIEW-0005-agent-vs-human-author-diff-audit.md)
- 自动化对标脚本：[scripts/run_diff_audit.py](../../scripts/run_diff_audit.py) 与模板 [templates/diff-report.md](../../templates/diff-report.md)
- 实测样例：`pilot-01-mood-indicator`、`pilot-02-distance-clock`、`pilot-03-smart-bin`（对比 Fab Academy 2024–2025 真实作者）以及 Wave 5 首个 v0.6 100/100 标杆项目 `pilot-09-lipo-solar-node`（已上架 [showcase/lipo-solar-node/index.html](../../showcase/lipo-solar-node/index.html)）。

## 预期与实际

- **预期**：盲测拿到 `100/100` 即代表工程设计已全面超越人类作者。
- **实际**：通过 `run_diff_audit.py` 批量解封对比 4 个满分项目后发现，数字门禁满分掩盖了 3 类高价值物理差距——① 活动机构线束抗拉/防松动（人类在智能垃圾桶 PCB 背面加螺旋端子）；② 机械辅件（堆叠排母、联轴器、面板延长线、磁铁间隙）标为 `E0_unverified` 尚未入库；③ 功能结构（百叶/仓盖止口）存在 `>45°` 悬垂打印姿态未优化。
- **结果性质**：数字门禁实测 + 真实 Fab Academy 人类作者实物复盘对照（`E2`）。

## 原始证据

- `pilot-09-lipo-solar-node` v0.6 硬评分：`hard_score = 100/100`——9 个严格 2-流形 STL（`open_edges=0 / non_manifold_edges=0 / winding_mismatches=0`），`board.kicad_pcb`（`80×60mm`，2 铺铜区，`0 errors / 0 warnings / 0 drill_hazards / 0 silk_overlaps / 0 non_45 / 0 zigzags`），C++ SIL 宿主机实测通过 672 周期低功耗与欠压滞回保护。
- `pilot-09` `dfm_gate.py` 同步检出 6 个零件含 `>45°` 悬垂面（`louver-1/2/3`、`top-cap`、`battery-lid`、`electronics-lid`），验证了 v0.6 DFM 门禁的真实诊断价值。
- `pilot-01` BOM 显式暴露 `Round Display` `Ø43.0mm` vs `catalog` `Ø39.0mm` 的尺寸差异，`pilot-02` BOM 显式暴露 4 个 `E0_unverified` 机械辅件。

## 根因与替代解释

- **为什么之前漏掉了人类经验**：盲测流程只闭环到 `run_shadow_eval.py grade`（验证确定性门禁），缺少一个“评完分再解封 `reference_sealed/` 做四象限拆解”的强制环节。
- **为什么太阳能锂电节点必须单独设红线**：普通桌面 USB 供电项目容错极高，而锂电池一旦被过长 M3 螺钉刺穿或过放锁死、或太阳能板直接并联电池导致夜间反灌/边充边放误判满电，都会带来真实安全隐患或现场失效。

## 修复与复测

1. 新增 [scripts/run_diff_audit.py](../../scripts/run_diff_audit.py) 与 [templates/diff-report.md](../../templates/diff-report.md)，硬性校验 `code_grade.json` 存在后才解封 `reference_sealed/summary.md`，防止盲测污染。
2. 升级 [AGENTS.md](../../AGENTS.md) Rule 14 为 `grade → run_diff_audit.py → knowledge harvest` 三步强约束。
3. 在 `pilot-01/02/03/09` 四个运行目录实测跑通 `run_diff_audit.py`，均顺利生成完整 `diff_packet.md`。

## 可复用规则

1. **盲测收尾三步铁律**：任何盲测运行在产出 `code_grade.json` 后，必须立刻运行 `python3 scripts/run_diff_audit.py <run_dir>`，重点提取**象限 A（人类赢了哪里）**与**象限 C（共同硬骨头）**回写知识库，同时拒绝模仿**象限 D（胶粘/混压等妥协做法）**。
2. **太阳能锂电户外节点 5 条硬红线**（经 `pilot-09` 验证）：
   - **独立防穿刺电池仓**：M3 紧固螺柱必须布置在电芯包络外侧并保留实体隔墙（参考 `≥ 5 mm` 径向净空），严禁螺钉从电池包投影区穿过；
   - **电源路径隔离（Load Sharing）**：5V 太阳能输入经肖特基二极管（如 `SS34`）防夜间反灌，电池端经 `AO3401A` P-MOSFET 与第二颗肖特基组成供电切换，避免充电芯片在带载时无法正常截止；
   - **微安级电池电压采样**：采用 `1MΩ / 1MΩ + 100nF` 滤波分压（静态漏电约 `2.1 µA`），配合固件欠压滞回与故障锁存，通过 C++ SIL 多周期（如 672 周期/7 天）宿主机仿真验证；
   - **百叶防斜雨 + 滴水弯**：传感器区采用 `≥ 3` 层下斜百叶罩阻挡太阳直射并保证自然对流，电子仓具防溅止口且侧向出线弯头向下形成滴水弯；
   - **打印姿态先于加支撑**：顶盖、仓盖等带止口件导出 STL 时应默认朝向最优打印面（平底贴板），减少 `dfm_gate.py` 报出的高悬垂支撑面。
3. **活动机构防松接线规则**：凡跨活动铰链（翻盖、云台、机械臂）的线束，结构端必须提供物理线夹/扎带孔或螺旋端子/带锁扣插头，并在文档写明最小弯曲半径与线长余量。

## 适用与不适用条件

- **适用**：所有 Fab Academy 盲测项目复盘；户外低功耗太阳能/锂电 IoT 节点（`≤ 5V` 太阳能板 + 单节带保护板 18650/LiPo）。
- **不适用**：高压市电（`> 24V`）、多串锂电池组（`2S+` 需独立均衡 BMS）或高寒地区户外长期部署（`< 0°C` 必须额外增加 NTC 低温禁充硬件保护）。

## 反模式

- **只看 `100/100` 就结束盲测**：忽略人类作者在胶粘、支撑、接线松动、跨工艺公差上花几周踩出的物理经验。
- **提前偷看 `reference_sealed/`**：破坏盲测客观性，导致底座能力评估失真。
- **把太阳能板与 TP4056/电池/MCU 简单并联且无防反灌二极管**：夜间太阳能板漏电拉干电池，且带载充电导致 TP4056 长期处于恒压浮充损伤电芯。

## 资产更新

- 技能卡：覆盖 `FA-02`、`FA-06`、`FA-08`、`FA-15`
- 模板／检查表：新增 [templates/diff-report.md](../../templates/diff-report.md)，更新 [AGENTS.md](../../AGENTS.md) Rule 14
- 工具脚本：新增 [scripts/run_diff_audit.py](../../scripts/run_diff_audit.py)
- 阶段复盘：新增 [REVIEW-0005](../reviews/REVIEW-0005-agent-vs-human-author-diff-audit.md)

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-10 | `pilot-01 / 02 / 03 / 09` 批量对标审计 | 4 个跨领域硬件盲测项目 | 4/4 生成 `diff_packet.md` 并产出 `REVIEW-0005` | 正式确立 Rule 14 三步闭环与户外锂电 5 条红线 |

## 失效与替代

暂无失效项；后续若引入自动化 E3 实测回写与 NTC 低温充电保护门禁，将基于本卡继续扩充。
