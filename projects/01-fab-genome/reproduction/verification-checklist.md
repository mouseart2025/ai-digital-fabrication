# 机械含羞草｜物理制造与整机验收总清单（人类检视与实测入口）

本清单将数字设计与物理加工串联成一条可直接照做的验证路径。完成每一步后，把卡尺实测值、照片或日志回填进对应 `Log`，即可将对应技能卡从 `E1/E2` 推进至 `E3（项目验证）`。

---

## Step 1｜现场盘点与基线冻结（G0 → G1）
- [ ] 在 [context/lab-profile.md](../../../context/lab-profile.md) 中补齐空间激光切割机型号/幅面、3D 打印机型号及手头 XIAO ESP32-S3、Grove ToF（VL53L0X）、Grove 光感、SG90/MG90S 舵机与 WS2812B 实测库存。
- [ ] 用游标卡尺 5 点实测 3 mm 桦木板实际厚度，若偏离 `3.0 mm` 则更新 [platform-v0.1.json](../genomes/platform-v0.1.json) 并将 `status` 改为 `frozen-g1`。

## Step 2｜方案 A 激光切割与公差闭环（Log 05 / `FA-02`）
- [ ] 按 [manufacturing-guide.md](../fabrication/manufacturing-guide.md) 先切 [birch-mimosa-01-laser.svg](../design/birch-mimosa-01-laser.svg) 右下角 **5 档 kerf 试片梳**。
- [ ] 若实测 `kerf` 偏离 `0.15 mm` 超过 `0.05 mm`，修改 `platform-v0.1.json` 后重跑 `python3 projects/01-fab-genome/generators/generate_cad.py` 再切全套 8 片木叶 + 8 根连杆（记录 Git diff 作为 `REQ-11` 物理反馈闭环证据）。

## Step 3｜3D 打印通用底座与方案 B 磨砂折纸花瓣（Log 05 / `FA-04`）
- [ ] 安装 `build123d` 并运行 `python3 projects/01-fab-genome/design/mimosa_base_and_petals.py` 导出 `STEP`/`STL`。
- [ ] 打印 1 个通用圆柱底座（哑光 PLA/PETG）与 6 片方案 B 磨砂花瓣（半透明 PETG/PLA）。
- [ ] **装电前空载手推验收**：分别装上方案 A 与方案 B 花冠，手推中心直推杆上下移动 `16 mm` / `18.5 mm`，确认无卡滞、无打架。

## Step 4｜阶段 A：XIAO + Grove 桌面行为原型联调（Log 04 / `FA-03`）
- [ ] 用 PlatformIO 编译并烧录 `[env:birch_mimosa]` 到 XIAO ESP32-S3（在 `main.cpp` 中接入真实 VL53L0X I2C 驱动）。
- [ ] 在串口 `115200 bps` 观察 JSON 遥测：验证 4 种状态均可触发、突然靠近时先害羞合拢、耐心停留后再缓慢舒展，且实测稳态电流 `≤ 500 mA`。
- [ ] 切换编译烧录 `[env:origami_lotus]`，确认同一块硬件立刻呈现不同的开合角（`145°` vs `130°`）与更快恢复节奏（`6 s` vs `12 s`）。

## Step 5｜阶段 B：自制 2 层 PCB 投板、焊接与限流通电（Log 06 / `FA-05`、`FA-07`）
- [ ] 参照 [pcb-design-brief.md](../electronics/pcb/pcb-design-brief.md) 与 [bom.csv](../electronics/pcb/bom.csv) 在 KiCad 10 中完成原理图与 `60 × 45 mm` 2 层板 Layout（XIAO 封装强制使用 `Seeed-Studio/OPL_Kicad_Library`）。
- [ ] 逐项通过 [pre-fab-checklist.md](../electronics/pcb/pre-fab-checklist.md) 中的 `kicad-cli` 0 ERC/DRC 门禁、板厂 3D 预览核验、裸板通断测试与 **可调限流电源 `5.0 V / 150 mA` 空载首次通电**。

## Step 6｜整机集成、30 分钟连续运行与双变体互换（G3 → G4 / `FA-14`、`FA-18`）
- [ ] 将自制 PCB 装入 3D 打印底座 4 颗 M3 螺柱，接好舵机、LED 与前端双传感器。
- [ ] **30 分钟连续运行测试（`REQ-13`）**：记录有无 ESP32 欠压复位、舵机卡滞或异常发热。
- [ ] **双变体互换验收（`REQ-12`）**：不改底座与 PCB，从方案 A（木片折叶）替换为方案 B（磨砂折纸）并刷入 `[env:origami_lotus]`，录制 15–30 秒对比演示视频，归档至 `Log 07` 完成项目收官。
