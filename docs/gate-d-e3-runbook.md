# Gate D 执行手册｜ISO/ASTM 52902 校准试片与双载体 E3 实打验收协议（`v1.0.0`）

本手册落实 [PRD v0.4](PRD-v0.4-l1-l2-l3-ssot-and-verification.md) 第 4.3 与第 5 节锁定的 Gate D 物理实证闭环：**先打 4 g 校准试片标定设备公差，再以 `AeroDial`（最短路径）与 `desk-break-semaphore`（L1/L2/L3 新链路）双载体完成 7 项客观物理验收并回写卡尺数据**，最终将驾驶舱证据徽章从 `Tier 2 / Tier 3` 正式晋级至 `Tier 4 · 实物实证`。

## 1. 第一步：生成并打印 4 g ISO/ASTM 52902 校准试片（< 30 分钟）

在目标打印机（如 Bambu Lab A1 + 0.4 mm 喷嘴 + 常用 PLA/PETG）上生成并切片打印校准试片：

```bash
python3 tools/fab_cad/fdm_calibration.py generate \
  --out /tmp/iso52902_fdm_coupon.stl \
  --spec-out /tmp/iso52902_coupon_spec.json
```

试片包含 5 项标准特征（理论体积约 `3.4 cm³`，PLA 耗材约 `4.2 g`，打印时长 `< 25 min`）：
1. `42.0 × 28.0 × 2.4 mm` XY 尺寸基准底板；
2. `14.2 × 8.4 mm` USB-C 注塑胶壳插槽量规；
3. `3.2 × 3.2 mm` M3 间隙穿孔量规；
4. `0.8 / 1.2 / 1.6 / 2.0 mm` 四级立式薄壁测试片；
5. `10.0 mm` 跨度桥接拱桥（顶梁厚 `2.0 mm`，净空 `6.0 mm`）。

打印冷却后用数显卡尺实测并生成本机 `printer_profile.json`（自动解锁驾驶舱 `Tier 3 · 公差校准`）：

```bash
python3 tools/fab_cad/fdm_calibration.py calibrate \
  --printer "Bambu Lab A1" \
  --material "PLA Matte" \
  --x 41.94 --y 27.96 \
  --m3-bore 3.04 \
  --usbc-w 14.06 --usbc-h 8.26 \
  --min-wall 0.8 \
  --bridge-sag 0.14 \
  --overhang-droop 0.20 \
  --out design/printer_profile.json
```

## 2. 第二步：双载体 E3 实打计划

| 载体项目 | 角色定位 | 重点验证链路 | 推荐优先顺序 |
|---|---|---|---|
| **Carrier 1：`AeroDial`** | `v1.0.0` 最短路径标杆 | 复用已有完整机电软交付件，快速跑通 4 g 试片 → 7 项物理验收 → `Tier 4` 闭环 | 优先首打（1 天内出结果） |
| **Carrier 2：`desk-break-semaphore`** | `v0.20.0` 新架构端到端载体 | 完整检验 L1 内胆 + L2 Wave-1 功能岛（OLED/按键/USB-C/Grove）+ L3 外衣 + 字段级 SSOT DAG | 紧随其后完成全栈验收 |

## 3. 第三步：7 项客观物理验收动作（`tools/fab_gates/e3_acceptance.py`）

任何案例晋级 `Tier 4 · 实物实证 (E3)` 必须全部通过以下 7 项检查，且绑定当前几何哈希（上游几何一改即自动标 `stale`）：

1. **`E3-01` 校准试片绑定**：项目已关联本机实测 `design/printer_profile.json`。
2. **`E3-02` 悬垂与桥接形变**：关键悬垂塌陷 `≤ 0.50 mm`，桥接中跨下垂 `≤ 2.0%` 跨度。
3. **`E3-03` 紧固件零扩孔装配**：BOM 全部螺钉、热熔螺母、承插口无需手钻扩孔或锉修即可顺畅装入。
4. **`E3-04` 插头 20 次实插拔**：真实注塑 USB-C 与 Grove 线缆连续插拔 **≥ 20 次**，无顶壳、别劲或开裂。
5. **`E3-05` 交互功能岛实测**：OLED 显示区无遮挡且玻璃不受压；按键回弹顺畅；传感器通风/蜂鸣器音孔导通。
6. **`E3-06` 拆装可维护性**：仅拆下约定数量的外板/底盖即可无损接触全部电子件与接插件。
7. **`E3-07` 卡尺回写与哈希绑定**：写入 `design/e3-caliper-record.json` 并与当前 `geometry_sha256` 一致；若实打失败，必须同步追加反例到 `log/pitfalls.yaml` 与 `tools/fab_gates/test_adversarial_gates.py`。

## 4. 回写与升级驾驶舱为 `Tier 4 · 实物实证`

实测完成后，既可用 `fab_check.py --record-e3` 回写卡尺数据，也可用 `tools/fab_gates/e3_acceptance.py` 生成标准 `design/e3-caliper-record.json` 与 `E3-ACCEPTANCE-SHEET.md`，随后重新编译驾驶舱：

```bash
python3 tools/fab_cockpit/build_cockpit.py <project_dir>/guide/cockpit-manifest.json
```

驾驶舱将自动校验 `verified == True` 且 `stale == False`，并在 Hero 顶栏亮起 **`Tier 4 · 实物实证`** 徽章。
