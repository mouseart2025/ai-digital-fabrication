---
id: LSN-0002
title: 同源零依赖生成管线：JSON 同步驱动 2D 激光、3D STL 与 KiCad PCB 预览
type: lesson
source_experiments: [EXP-0102]
source_projects: [01-fab-genome]
skills: [FA-01, FA-02, FA-04, FA-05, AI-02, AI-04]
applies_to_process: [laser-cutting, 3d-printing, pcb-design]
applies_to_hardware: [xiao-esp32s3, grove]
applies_to_tools: [python3, build123d, kicad]
lifecycle: draft
evidence: E2
created: 2026-12-04
last_reused: 2026-12-04
supersedes: []
---

# LSN-0002｜同源零依赖生成管线：JSON 同步驱动 2D 激光、3D STL 与 KiCad PCB 预览

## 一句话经验

在无重型 CAD/EDA 本地依赖的环境中，用纯 Python 标准库围绕同一份 `platform.json` + `genome.json` 构建 2D 激光 SVG（自带试片梳）、3D 二进制 STL 与 2 层 KiCad `.kicad_pcb`/渲染 SVG 生成管线，并加入件数与边距硬断言，可以消灭“空目录缺文件”、“2D 排版静默漏件”和“看不到 PCB 长相”三类典型工程断点。

## 来源与上下文

- 来源项目：[Log 03](../../projects/01-fab-genome/log/log-03-parametric-cad.md)、[Log 06](../../projects/01-fab-genome/log/log-06-pcb-design-and-bringup.md)
- 环境：macOS 本机 Python 3（未安装 `build123d` 与 KiCad GUI）

## 预期与实际

- 预期：写完 `build123d` 脚本与 PCB 文字任务书即可进入下一阶段。
- 实际：未安装重型库导致 `design/exports/` 缺失真实 `.stl`；初版 2D 激光排版循环因边界 `break` 静默少排 4 根连杆；纯文字 PCB 任务书让人无法直观审查板子布局。
- 结果类型：数字制造管线验证（实物加工与 KiCad 实板 DRC 待执行）。

## 原始证据

- 2D 生成器：[generate_cad.py](../../projects/01-fab-genome/generators/generate_cad.py) → [birch-mimosa-01-laser.svg](../../projects/01-fab-genome/design/birch-mimosa-01-laser.svg)
- 3D STL 生成器：[generate_3d_stl.py](../../projects/01-fab-genome/generators/generate_3d_stl.py) → 4 个封闭二进制 STL
- PCB 生成器：[generate_pcb.py](../../projects/01-fab-genome/generators/generate_pcb.py) → [mimosa-base.kicad_pcb](../../projects/01-fab-genome/electronics/pcb/mimosa-base.kicad_pcb) + [mimosa-base-render.svg](../../projects/01-fab-genome/electronics/pcb/mimosa-base-render.svg)

## 根因与替代解释

- **根因**：把设计产物绑死在尚未安装的外部重型软件上，且缺少“导出件数 == 需求件数”的自动化断言。

## 修复与复测

- 补齐零依赖 Python 导出器并全部接入 `.github/workflows/validate.yml`，每次推送自动重跑生成与边距/壁厚校验。

## 可复用规则

1. 每个硬件项目均应由同一份 `platform.json` 驱动结构尺寸、安装孔距与 PCB 板框，消除跨学科坐标漂移。
2. 2D 排版脚本必须内置“实际排入件数 == 目标件数”断言，且默认在板材边角排入 kerf 校准试片梳。
3. PCB 设计必须同步产出可视化渲染图与 `.kicad_pcb` 草案供人眼初审，同时明确标注“投板前必须经人工 KiCad ERC/DRC 与官方封装复核”。

## 适用与不适用条件

- 适用：常规 2 层原型载板、激光切割结构件与基础几何 3D 打印外壳。
- 不适用：复杂自由曲面造型或高速多层阻抗控制板（仍需专业 CAD/EDA 深度编辑）。

## 反模式

- **只交源码不交可预览/可切片产物**：让审阅者先配半天 Python 依赖才能看到模型或电路板。

## 资产更新

- 技能卡：[FA-01](../../skills/nodes/FA-01-parametric-cad.md)、[FA-05](../../skills/nodes/FA-05-electronics-design.md)
- CI 门禁：`.github/workflows/validate.yml`

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-04 | 01-fab-genome | 首次沉淀 | 4 套生成器全部通过 CI 校验 | — |

## 失效与替代

暂无失效记录。
