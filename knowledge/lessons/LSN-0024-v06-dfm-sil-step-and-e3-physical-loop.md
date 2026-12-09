---
id: LSN-0024
title: v0.6 工程能力跃迁：严格 2-流形 DFM 门禁、C++ SIL 宿主机实测、STEP 双轨与 E3 实物闭环
type: lesson
source_experiments: []
source_projects:
  - evals/fab-academy-shadow/runs/pilot-07-smart-planter
  - evals/fab-academy-shadow/runs/pilot-08-macro-knob-deck
skills: [FA-01, FA-05, FA-08, FA-11, FA-14]
applies_to_process: [mechanical-design, 3d-printing, embedded-programming, system-integration]
applies_to_hardware: [xiao-esp32s3]
applies_to_tools: [python3, clang++, kicad9, build123d]
lifecycle: draft
evidence: E2
created: 2026-12-10
last_reused: 2026-12-10
supersedes: []
---

# LSN-0024｜v0.6 工程能力跃迁：严格 2-流形 DFM 门禁、C++ SIL 宿主机实测、STEP 双轨与 E3 实物闭环

## 一句话经验

**当 v0.5 门禁在连续 5 个项目上饱和到 100/100 后，提升 Agent 工程能力的关键是把评分从“数字卫生”升级到“制造与运行真实性”：用 `dfm_gate.py` 强制卡住严格 2-流形（`over2 == 0`）、法线朝外与离线四视图渲染；用 `firmware_gate.py` 真编译运行 C++ SIL 宿主机单测并纳入 15 分权重；提供 `step_export.py` 支持工业可编辑 STEP 双轨交付；并通过 E3 卡尺回写单与 Wave 5 更高难度考纲持续拉高能力边界。**

## 来源与上下文

- 实战来源：Wave 4（`pilot-07` / `pilot-08`）五连满分后的系统能力瓶颈诊断：
  1. `pilot-07` 的 `plant-pot.stl` 虽然 `open_edges == 0`，但仍存在 `non_manifold_edges (over2) == 2`，仅查开放边无法拦住非流形共享边。
  2. `pilot-06` / `07` / `08` 虽写了 C++ 宿主机测试文件，但旧版 `firmware_gate.py` 在未装 PlatformIO 时直接跳过，且 100 分硬门禁未对固件实测赋权。
  3. 仅交付 STL 难以让教师/工程师在 Fusion 360 / SolidWorks 中二次微调公差，需引入 `tools/fab_cad/step_export.py` 打通 `build123d` / OpenCASCADE 双轨。
  4. 为防止底座长期停留在 E2 数字验证，建立了 [projects/02-macro-knob-deck-e3/E3-FABRICATION-AND-CALIPER-LOG.md](../../projects/02-macro-knob-deck-e3/E3-FABRICATION-AND-CALIPER-LOG.md) 实物打样与卡尺回写单，并新增 Wave 5 两道高难盲测题（太阳能锂电气象站 + 齿轮传动调角台灯）。

## 四项 v0.6 落地基线

1. **严格 DFM 与四视图自检**：调用 `python3 tools/fab_gates/dfm_gate.py <exports_dir> --render <out.png>`，要求 `open_edges == 0`、`non_manifold_edges == 0`、`winding_mismatches == 0`、`signed_volume > 0`，并自动输出等轴测/正/侧/俯四视图 PNG。
2. **C++ SIL 宿主机单测真执行**：`tools/fab_gates/firmware_gate.py` 自动调用系统 `clang++` / `g++` 编译运行 `firmware/**/*test*.cpp`，在 v0.6 评分表占 **15 分**（静态 5 + SIL 实跑 PASS 5 + 真机编译/工程配置 5）。
3. **STL + STEP 工业双轨**：有 `build123d` 环境时优先通过 [tools/fab_cad/step_export.py](../../tools/fab_cad/step_export.py) 同步产出 `.stl` 与 ISO 10303-21 `.step`。
4. **E2 → E3 物理回写**：完成实物打印与打板后，按 E3 实测单把真实卡尺偏差回写 `catalog/tolerances.yaml` 与对应经验卡。

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-10 | v0.6 底座升级并在 `pilot-07` / `pilot-08` 回归实测 | 全量 DFM + SIL 宿主机单测真编译 | 新门禁立刻区分出 `pilot-07` 的 `over2=2`（97/100）与 `pilot-08` 的严格全绿（100/100） | 首次归档 |
