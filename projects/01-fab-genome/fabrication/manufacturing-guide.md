# 机械含羞草｜物理制造与公差校准操作手册（Log 05）

本手册供人类制作者在 Fab Lab 现场按步执行激光切割、3D 打印、试片公差回写与机械装配验证。**所有上机参数须先对照空间设备安全规范人工确认，严禁无人值守加工。**

## 1. 激光切割：方案 A 桦木折叶与连杆（FA-02）

### 1.1 加工前准备与安全检查
- **批准材料**：标称 `3.0 mm` 椴木／桦木胶合板（严禁使用 PVC、含氯板材或未知成分板材）。
- **卡尺实测**：用游标卡尺在板材四角和中心测量 5 点厚度，记录均值（例如 `2.92 mm`）填入 [context/lab-profile.md](../../../context/lab-profile.md)。
- **导入源文件**：[birch-mimosa-01-laser.svg](../design/birch-mimosa-01-laser.svg)（真 1:1 毫米单位，`190 × 195 mm`）。
  - 红色 `#ff0000`：切割层（Cut）
  - 蓝色 `#0000ff`：编号与标尺雕刻层（Engrave）

### 1.2 先切试片梳，再切整板（物理反馈闭环 `REQ-11`）
1. 先单独切割右下角的 **5 档 kerf 试片梳**（`2.80 / 2.85 / 2.90 / 2.95 / 3.00 mm`）。
2. 将同块木板插入各槽，记录“微紧可手插不裂”的槽宽 `W_fit`，推算实测割缝 `kerf_real = 实测板厚 - W_fit`（同时实测一颗 `Ø2.0 mm` 销轴插入孔的松紧）。
3. 若 `kerf_real` 与默认 `0.15 mm` 偏差超过 `0.05 mm`，**不要手动在 Illustrator 里改图**——直接修改 [platform-v0.1.json](../genomes/platform-v0.1.json) 中的 `sheet_thickness_mm` 与 `kerf_mm`，然后重新执行：
   ```bash
   python3 projects/01-fab-genome/generators/validate_genome.py
   python3 projects/01-fab-genome/generators/generate_cad.py
   ```
4. 确认重新生成的 SVG 无误后，再切割完整的 **8 片木叶 + 8 根刚性连杆**。

## 2. 3D 打印：通用底座与方案 B 磨砂折纸花瓣（FA-04）

### 2.1 导出 3D `STEP` / `STL`
在已安装 `build123d` 的 Python 环境中运行：
```bash
pip install build123d
python3 projects/01-fab-genome/design/mimosa_base_and_petals.py
```
导出文件位于 `projects/01-fab-genome/design/exports/`。

### 2.2 推荐切片基准参数（0.4 mm 喷嘴）
| 零件 | 推荐耗材 | 层高 / 壁厚 / 填充 | 关键装配核对 |
|---|---|---|---|
| 通用底座壳体（`mimosa-base-platform`） | 哑光深灰或白色 PLA / PETG | `0.20 mm` / `3 墙` / `15% Gyroid` | 实测 `60 × 45 mm` PCB 4 螺柱孔距、前端传感器窗与后置 USB-C 开口 |
| 方案 B 折纸花瓣（`origami-lotus-02-petal` × 6） | **半透明本色／磨砂白 PETG 或 PLA** | `0.16 mm` / `2–3 墙`（无内部填充杂纹） | 确保 `1.6 mm` 薄壁透光均匀，且 `Ø2.3 mm` 销孔通畅无堵孔 |

## 3. 空载机械联调检查表（装电前必过）

- [ ] 8 片方案 A 木叶均已装入顶环铰接孔，手推中心推杆上下移动 `16 mm`，全程无明显阻滞或偏磨。
- [ ] 替换安装 6 片方案 B 磨砂花瓣到**同一底座**，手推推杆移动 `18.5 mm`，开合顺滑、互不打架。
- [ ] 记录卡尺实测误差、装配照片与任何回写 `platform-v0.1.json` 的 Git diff，填入 [Log 05](../log/log-05-fabrication-prep.md)。
