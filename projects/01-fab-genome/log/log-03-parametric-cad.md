---
id: LOG-03
title: Log 03｜2D/3D 参数化 CAD：同一脚本驱动双变体与激光切割图
project: 01-fab-genome
fab_modules: [FA-01, FA-02, FA-04]
ai_crosscutting: [AI-02, AI-04, AI-06]
status: published
evidence: E2
date: 2026-12-04
---

# Log 03｜2D/3D 参数化 CAD：同一脚本驱动双变体与激光切割图

> **本节一句话总结：** 编写了直接读取 `platform-v0.1.json` 与两个正式 `Genome` 的参数化生成脚本，一键输出方案 A（木片含羞草）的 1:1 毫米级激光切割图（含 kerf 补偿、全部 8 片折叶、8 根刚性连杆与试片梳）以及双变体几何预览图，并同步完成 3D 底座与方案 B 折纸花瓣的 `build123d` 参数化源码。

## 1. 本节目标与想法

- **对应 Fab Academy 模块**：`FA-01` Computer-Aided Design（输出可编辑的参数化源文件，而非静态网格或图片），提前衔接 `FA-02`（激光切割排版与 kerf 补偿）与 `FA-04`（3D 打印底座与薄壁花瓣）。
- **本节要验证的关键问题**：不手动拖鼠标画两套图，能否让**同一份参数化代码**直接消费 [Log 02](log-02-spec-and-genome.md) 锁定好的 JSON 规格，自动算出方案 A 和方案 B 的几何差异，并在导出激光图前自动检查孔边壁厚和加工幅面？

## 2. 双变体几何预览与 1:1 激光切割排版

下图由 [generate_cad.py](../generators/generate_cad.py) 读取 `platform-v0.1.json`、`genome-01-birch-mimosa.json` 与 `genome-02-origami-lotus.json` 实时计算生成：

![双变体参数化 CAD 顶视与侧视预览](assets/log-03-dual-variant-preview.svg)

### 方案 A（木片含羞草）1:1 激光切割图关键参数

脚本自动生成的 [birch-mimosa-01-laser.svg](../design/birch-mimosa-01-laser.svg) 采用真毫米单位（`190 × 195 mm`，严守 `200 × 200 mm` 保守幅面），红色细线（`#ff0000`）为切割路径、蓝色（`#0000ff`）为编号与标尺雕刻：

| 制造参数 | 脚本自动计算值 | 依据与安全校验 |
|---|---|---|
| 板材幅面 | `190.0 × 195.0 mm` | 自动校验 `≤ 200 × 200 mm` 加工床面 |
| 折叶与连杆数量 | `8` 片镂空木叶（`72 mm`）+ `8` 根刚性连杆（孔距 `22 mm`） | 全部嵌套在一张板内，避免二次换料 |
| 铰接销孔径（含 kerf 补偿） | `Ø 2.10 mm`（`2.0 + 0.25 - 0.15`） | 扣除激光割缝 `0.15 mm` 后贴合 `Ø 2.0 mm` 销轴 |
| 折叶透光槽宽 | `7.05 mm`（由 `aperture_ratio = 0.30` 驱动） | 合拢时均匀透出内部暖琥珀光 |
| 最小孔边壁厚（Ligament） | `6.95 mm`（校验门禁 `≥ 2.5 mm`） | 防止木片受力开裂 |
| 附带公差试片梳 | `2.80 / 2.85 / 2.90 / 2.95 / 3.00 mm` 五档卡槽 | `Log 05` 上机前先切此试片实测真实板厚与 kerf |

### 3D 参数化底座与方案 B 折纸花瓣（`build123d`）

[mimosa_base_and_petals.py](../design/mimosa_base_and_petals.py) 采用首轮调研选定的 `build123d` B-Rep 语法编写，直接读取 `platform-v0.1.json` 生成共享圆柱底座（`Ø92 × 58 mm`、壁厚 `2.4 mm`、4 颗适配 `60 × 45 mm` PCB 的螺柱、前端传感器窗与后置 USB-C 口），并读取 `genome-02-origami-lotus.json` 生成 `1.6 mm` 薄壁折纸花瓣，本机安装 `build123d` 后可直接导出 `STEP` 与 `STL`。

## 3. AI 协作实录

| 环节 | 交给 AI 的任务与上下文 | AI 产出 | 人工审核与修改（采纳／改写／否决） |
|---|---|---|---|
| 2D 参数化激光生成 | 用零依赖 Python 读取 JSON 规格，输出 1:1 毫米 SVG 与双变体预览图 | 产出 `generate_cad.py`、`birch-mimosa-01-laser.svg` 与 `log-03-dual-variant-preview.svg` | 首次生成后自查发现底部单行只排下了 4 根连杆，立刻改为 2×4 排布补齐全部 8 根连杆 |
| 3D B-Rep 底座源码 | 编写 `build123d` 底座与方案 B 花瓣参数化脚本 | 产出 `mimosa_base_and_petals.py` | 采纳初稿；待本机安装 `build123d` 导出 `STEP` 并在切片软件中做 3D 干涉与悬垂复核 |

## 4. 验证与踩坑记录

- **已捕捉并修复的排版缺陷**：初版 `generate_cad.py` 将刚性连杆排在底部单行，受限于右侧 kerf 试片梳占位只排下了 4 根（少了一半）。自查后改为 `2 × 4` 双行紧凑排布，完整输出全部 8 片折叶 + 8 根连杆 + 5 档 kerf 试片梳，总尺寸 `190 × 195 mm`。
- **尚未完成的实物与 3D 验证**：当前机器未安装 `build123d`，故 3D `STEP` 导出与 `clearance()` 3D 碰撞检测暂未本地执行（仅完成了 2D 几何壁厚与幅面校验）；实体切割留待 `Log 05` 完成。

## 5. 可复现源文件清单

- 2D 参数化生成脚本（零依赖，可直接运行）：[generate_cad.py](../generators/generate_cad.py)
- 方案 A 1:1 毫米激光切割图：[birch-mimosa-01-laser.svg](../design/birch-mimosa-01-laser.svg)
- 3D `build123d` 底座与花瓣源码：[mimosa_base_and_petals.py](../design/mimosa_base_and_petals.py)
- 双变体几何预览图：[assets/log-03-dual-variant-preview.svg](assets/log-03-dual-variant-preview.svg)

## 6. 本节沉淀（反哺技能树与知识库）

- **代码化排版必须带“件数断言”**：AI 生成 2D 排版循环时容易因边界 `break` 静默丢零件（如初版少排 4 根连杆）；后续应在脚本里把 `generated_links == petal_count` 写进硬断言，避免切完板材才发现少件。
