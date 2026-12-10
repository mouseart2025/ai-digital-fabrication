---
id: REVIEW-0005
title: Agent vs. 人类作者首次系统对标复盘（pilot-01 / 02 / 03 / 09 盲测解封审计）
period: 2026-12-10（v0.6.1 → v0.6.2）
scope: Diff Audit 管线建设 + 3 项真实 Fab Academy 人类作者项目（2024–2025）与 Wave 5 首个 v0.6 满分项目（pilot-09）解封对标
status: completed
created: 2026-12-10
---

# REVIEW-0005｜Agent vs. 人类作者首次系统对标复盘

## 1. 本轮输入

本轮复盘正式建立并运行了**「盲测评分 → 解封对标 → 知识回流」**收益管线（[templates/diff-report.md](../../templates/diff-report.md)、[scripts/run_diff_audit.py](../../scripts/run_diff_audit.py) 与 [AGENTS.md](../../AGENTS.md) Rule 14），在严格确认 `code_grade.json` 已落盘的前提下，首次批量解封 `reference_sealed/summary.md` 并对 4 个盲测运行产出进行逐项比对：

1. `pilot-01-mood-indicator`（`pre-0.6`, `100/100`）↔ **Siyuan Fan**（Fab Academy 2024 · Formshop，[fa-2024-formshop-mood-indicator](../../evals/fab-academy-shadow/cases/fa-2024-formshop-mood-indicator/reference_sealed/summary.md)）
2. `pilot-02-distance-clock`（`pre-0.6`, `100/100`）↔ **Jiawei Liang**（Fab Academy 2024 · Chaihuo Lab，[fa-2024-chaihuo-distance-clock](../../evals/fab-academy-shadow/cases/fa-2024-chaihuo-distance-clock/reference_sealed/summary.md)）
3. `pilot-03-smart-bin`（`pre-0.6`, `100/100`）↔ **Roshan Rai**（Fab Academy 2025 · Bhutan，[fa-2025-bhutan-smart-bin](../../evals/fab-academy-shadow/cases/fa-2025-bhutan-smart-bin/reference_sealed/summary.md)）
4. `pilot-09-lipo-solar-node`（`v0.6.0/0.6.1`, `100/100`）↔ **Wave 5 Held-Out 考纲基准**（[fa-2026-lipo-solar-node](../../evals/fab-academy-shadow/cases/fa-2026-lipo-solar-node/reference_sealed/summary.md)）

## 2. 跨案例四象限核心发现

### 象限 A｜人类作者赢了哪里（Human Wins — 必须收编进底座的物理世界经验）

| 案例 | 人类作者实录经验 | Agent 盲测暴露出的盲区 | 转化方向 |
|---|---|---|---|
| `pilot-01`（情绪指示器） | 曲面外壳在 FDM 自动支撑下表面脏乱，被迫改手动支撑；Type-C 与后置开关对位容错极窄 | Agent 虽免胶水，但 `bom.csv` 暴露出 `Round Display` 按 `Ø43.0mm` 建模而 `catalog/seeed-cots/` 记为 `Ø39.0mm` 的尺寸冲突，且堆叠排母（`8.5mm`）未入库 | 在 `LSN-0025` 锁定外购件尺寸冲突强制复核与平底免支撑拆件原则 |
| `pilot-02`（距离时钟） | 亚克力激光切割表盘/指针与 3D 打印框架混装的真实对位公差，以及物理回零的实测调校 | Agent 的 BOM 中有 4 项关键机械/传感辅件（`SS49E` 霍尔、`Ø3×1.5` 磁铁、`Ø14` USB-C 面板延长线、`Ø6×18` 铜联轴器）标为 `E0_unverified`，且早期载板塞入 12 颗离散 WS2812B | 强化 COTS 机械辅件入库与 Rule 13 载板复杂度红线 |
| `pilot-03`（智能垃圾桶） | ShopBot CNC 主箱体翻盖运动导致板外导线易松脱，原作者专门在 PCB 背面加装**螺旋接线端子**做防松固定 | Agent 使用 `HY2.0-4P` 插座但未校验活动翻盖铰链处的线束长度与应力释放；且早期无 `context_volumes` 展示 CNC 主箱体 | 将活动机构线束抗拉/应力释放与 `context_volumes` 整机参考壳纳入硬检查 |
| `pilot-09`（太阳能气象节点） | 户外百叶箱需兼顾斜雨防溅、自然对流、紫外耐候与低温（`<0°C`）锂电禁充安全 | `dfm_gate.py` 实测检出 6 个零件存在 `>45°` 悬垂（3 层 40° 百叶 + 顶盖/仓盖止口），需翻转打印姿态或加支撑；低温禁充与户外 UV/O-ring 密封仍停留在 E2 数字阶段 | 在 `LSN-0025` 固化太阳能锂电安全红线，并在下一步 E3 实物环节补测 |

### 象限 B｜Agent 赢了哪里（Agent Wins — 底座确定性工程已彻底消除的人类返工）

1. **免胶水可拆卸结构（`pilot-01`）**：原作者因缺圆形屏 STEP 文件被迫用 411 胶水粘死屏幕；Agent 直接生成前面板 + `mood-retainer` 压环 + 3×M2.5 凸台可拆装配，并为舵机自动补齐 `1.0A PPTC` 与 `470µF` 储能电容。
2. **静音自锁执行器与光学防漏光（`pilot-02`）**：原作者使用步进电机 + 淘宝超声波模块并经历漫长 PCB 调试；Agent 自动改用静音自锁 `1218-N20` 蜗杆电机 + `DRV8833` + `Grove VL53L0X` 独立遮光环（`tof-baffle`）+ `1N4148` 降压解决 3.3V 驱动 WS2812B 电平兼容 + 圆形结构 PCB（`0 error / 0 unconnected`）。
3. **3.3V 原生传感与电源保护（`pilot-03`）**：原作者混合使用 5V 超声/5V ToF 与 3.3V XIAO ESP32-C3；Agent 统一替换为双路 3.3V `Grove VL53L0X` + 双路 `MF-R110` 自恢复保险丝 + `470µF + 220µF` 去耦 + 5 个测试点 + 宿主机 C++ 状态机单测。
4. **v0.6 全闭环工程交付跃升（`pilot-09` 对比 `pilot-01~03`）**：
   - `pilot-01~03`（`pre-0.6`）普遍缺少 `.kicad_sch` 原理图、缺少驾驶舱 `assembly_steps / hardware_items / context_volumes`、部分仅用 Python 模拟测试；
   - `pilot-09`（`v0.6.0`）一次跑出 **9 个严格 2-流形 STL**（`open_edges=0 / non_manifold_edges=0 / winding_mismatches=0`）、**完整 KiCad 9 原理图 + 2 层 80×60mm 铺铜 PCB**（`DRC 0 errors / 0 warnings / 0 drill_hazards / 0 silk_overlaps / 0 non_45 / 0 zigzags`）、**真实编译运行的 672 周期 C++ SIL 宿主机测试**，以及带 **4 步装配引导 + 11 外购件 + 3 参考壳** 的交互式驾驶舱。

### 象限 C｜双方共同的硬骨头（Shared Hard Problems）

1. **非标准机械辅件的实测尺寸缺口**：联轴器、面板延长线、霍尔/磁铁间隙、堆叠排母高度在 `catalog/seeed-cots/` 中尚未覆盖，容易成为 E2→E3 装配时的最后 1mm 卡点。
2. **复杂功能结构（百叶/止口）的免支撑打印姿态优化**：`dfm_gate.py` 已经能精准报出 `high_overhang_parts`，但 CAD 生成器尚未自动把翻盖/顶盖旋转为“倒扣平底打印姿态”以消除无谓支撑。
3. **跨活动铰链的线束疲劳与户外防候性**：数字门禁能检查静载过线槽，但尚无法模拟反复开合 1000 次后的线缆磨损、O-ring 压缩量与户外低温锂电充电保护。

### 象限 D｜人类作者的过时/妥协做法（Agent 不应模仿）

- 用 **411 胶水粘死屏幕与外壳**（`fa-2024-formshop-mood-indicator`）：彻底破坏可维修性，必须坚持沉台 + 压环/螺柱机械固定。
- **5V 传感器与 3.3V 主控混接无电平保护**（`fa-2025-bhutan-smart-bin`）：易损 IO 或引发误触发，应优先选用 3.3V 原生 Grove 模组。
- **手工飞线与无测试点/无去耦单板**（`fa-2024-chaihuo-distance-clock`）：延长调试周期，必须继续坚持 `constraints.yaml` 先行与标准门禁。

## 3. 经验沉淀与资产更新

- 新增模板：[templates/diff-report.md](../../templates/diff-report.md)（四象限对标复盘模板）。
- 新增工具：[scripts/run_diff_audit.py](../../scripts/run_diff_audit.py)（强制 `code_grade.json` 门禁保护，避免盲测污染）。
- 制度升级：[AGENTS.md](../../AGENTS.md) Rule 14 正式升级为 **`grade → run_diff_audit.py → knowledge harvest`** 三步硬闭环。
- 新增经验卡：[LSN-0025｜人机对标收益管线与太阳能锂电户外节点硬红线](../lessons/LSN-0025-human-vs-agent-gap-harvest-and-solar-lipo-redlines.md)。

## 4. 下一轮最小行动

1. 待 `pilot-10-geared-desk-lamp` 交卷后，立即执行 `grade → run_diff_audit.py` 验证齿轮连杆类项目的 v0.6 闭环与悬垂姿态优化。
2. 在下一版 `catalog/seeed-cots/` 扩充时，优先补齐 `xiao-round-display` 实测外径复核（`Ø39.0` vs `Ø43.0`）以及高频机械辅件（堆叠排母、联轴器、USB-C 面板延长线）。
3. 推进 [Project 02 实物制造与卡尺日志](../../projects/02-macro-knob-deck-e3/E3-FABRICATION-AND-CALIPER-LOG.md)，完成首轮 E2 → E3 物理实测回写。
