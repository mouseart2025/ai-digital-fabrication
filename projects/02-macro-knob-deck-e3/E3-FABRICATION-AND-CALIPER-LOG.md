# E3 物理实物打样与卡尺实测回写单｜Macro Knob Deck（pilot-08）

- **项目来源**：Wave 4 盲测保留集 `fa-2026-macro-knob-deck`（`pilot-08-macro-knob-deck`，v0.5/v0.6 数字门禁 `100/100`）
- **交互驾驶舱**：[打开 3D 驾驶舱](../../showcase/macro-knob-deck/index.html)
- **目标证据跃迁**：`E2（全量数字门禁通过）` → **`E3（真机打印 + 嘉立创打板焊接 + 卡尺公差回写 `catalog/tolerances.yaml`）`**

---

## 1. 制造准备清单（1 天可落地）

### 1.1 FDM 3D 打印（Bambu Lab A1 / 0.4 mm 喷嘴）
| 零件 STL | 建议材料与参数 | 关键公差核查点 |
|---|---|---|
| `upper-shell.stl` | PLA/PETG · 0.16 mm 层高 · 4 壁 · 35% 填充 | 后壁 USB-C 沉孔与 `xiao-esp32s3` 对齐度 |
| `bottom-cover.stl` | PLA/PETG · 0.16 mm 层高 · 4 壁 | M3 沉头孔深度与防滑脚垫凹槽 |
| `switch-plate.stl` | PLA/PETG · **0.15 mm 层高 · 100% 实心** | 4×MX 轴方孔（设计值 `14.15–14.25 mm` / 板厚 `1.5 mm`） |
| `knob.stl` | PLA+ / 金属丝绸 PLA · 0.15 mm 层高 | EC11 梅花/D 轴内孔插拔紧度 |
| `light-pipe-1..4.stl` | 透明/乳白 PETG · 0.10 mm 层高 · 100% 填充 | 4 路导光柱无卡滞落位 |

### 1.2 2 层 PCB 打样（嘉立创 1.6 mm FR-4 / 1 oz）
- 制造包：`macro-knob-deck` Gerber ZIP（KiCad 9 DRC `0 error / 0 warning / 0 zigzag`）
- 关键外购件：`Seeed XIAO ESP32S3` ×1、MX 机械轴 ×4、EC11 带按压旋转编码器 ×1、`WS2812B-5050` ×4、M3×6 热熔螺母与 M3 沉头螺丝 ×4。

---

## 2. G1–G5 实物验收与游标卡尺实测表（打样后填写）

| 闸门 | 检验项 | 设计标称值 | 实测值（卡尺 / 手感） | 判定（PASS / 需修） | 拟回写目标 |
|---|---|---|---|---|---|
| **G1** | MX 机械轴卡扣孔（4 处） | `14.20 mm` × `1.5 mm` | `___ mm` / 卡扣松紧：___ | [ ] | `catalog/tolerances.yaml` (`mx_switch_cutout`) |
| **G2** | EC11 编码器轴孔与旋钮帽净空 | 轴孔防转 / 键帽净距 `≥2 mm` | `___ mm` / 旋转无刮擦：___ | [ ] | `catalog/tolerances.yaml` (`ec11_shaft_fit`) |
| **G3** | 后壁 USB-C 沉孔（12° 倾角对齐） | `≥12.0 × 7.0 mm` 护套让位 | `___ × ___ mm` / 插拔顺畅：___ | [ ] | `LSN-0022` 复用表 |
| **G4** | M3 热熔螺母柱与底盖沉头锁紧 | 孔径 `4.0 mm` / 拆 ≤4 颗螺丝 | 拉拔稳固 / 底面齐平：___ | [ ] | `catalog/tolerances.yaml` (`m3_heatset_pla`) |
| **G5** | 限流 5V 上电 + 3 层 HID/MIDI 实测 | 静态电流 `<120 mA` · 0 误触发 | 实测 `___ mA` · 3 层切换：___ | [ ] | 晋级 `LSN-0022` 至 `validated_pattern` (`E3`) |

---

## 3. 实物回写动作（完成后执行）

1. 将上表实测偏差（例如“PLA 0.16 mm 层高下 MX 轴孔 `14.20 mm` 偏松 `0.05 mm`，建议改 `14.15 mm`”）更新进 [catalog/tolerances.yaml](../../catalog/tolerances.yaml)。
2. 在 [knowledge/lessons/LSN-0022-wet-dry-isolation-inductive-load-and-hid-tolerances.md](../../knowledge/lessons/LSN-0022-wet-dry-isolation-inductive-load-and-hid-tolerances.md) 的「复用记录」表中新增一行实测结果，并将 `evidence` 从 `E2` 晋级为 `E3`。
3. 运行 `python3 scripts/validate_repo.py` 确认 0 错误后提交。
