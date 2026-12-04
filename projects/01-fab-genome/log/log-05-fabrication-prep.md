---
id: LOG-05
title: Log 05｜数字切割与 3D 打印制造准备与公差校准方案
project: 01-fab-genome
fab_modules: [FA-02, FA-04]
ai_crosscutting: [AI-05, AI-07]
status: in-progress
evidence: E1
date: 2026-12-04
---

# Log 05｜数字切割与 3D 打印制造准备与公差校准方案

> **本节一句话总结：** 完成方案 A 激光切割与通用底座／方案 B 3D 打印的全部现场制造准备包、先试片再回写源码的公差闭环流程与空载手推验收表；严格遵守“未上机实测不升 E2/E3”红线，当前保持 `in-progress / E1` 等待现场加工数据回填。

## 1. 本节目标与想法

- **对应 Fab Academy 模块**：`FA-02` Computer-Controlled Cutting（设备表征与 kerf 补偿）+ `FA-04` 3D Scanning and Printing（打印设计规则与装配间隙验证）。
- **核心验证点（`REQ-11` 物理反馈闭环）**：现场切割试片后，如果发现真实木板厚度或割缝与预设值（`3.0 mm` / `0.15 mm`）不同，必须通过修改 `platform-v0.1.json` 并重新运行 `generate_cad.py` 修复，而不是手工在矢量软件里拉扯导出的 SVG。

## 2. 制造准备清单

完整分步操作见 [manufacturing-guide.md](../fabrication/manufacturing-guide.md)，核心步骤为：
1. **先测板材再切试片梳**：5 点游标卡尺测板厚 → 切 [birch-mimosa-01-laser.svg](../design/birch-mimosa-01-laser.svg) 右下角 5 档 kerf 试片梳 → 实测回写 `platform-v0.1.json` → 重新生成并切全套 8 片木叶 + 8 根连杆。
2. **打印通用底座与方案 B 花瓣**：运行 [mimosa_base_and_petals.py](../design/mimosa_base_and_petals.py) 导出 `STEP`/`STL` → 打印哑光底座与半透明磨砂花瓣。
3. **装电前空载手推验证**：分别装上方案 A 与方案 B 花冠，手动上下推拉中心推杆确认 `16 mm` / `18.5 mm` 行程顺滑无卡滞。

## 3. AI 协作实录

| 环节 | 交给 AI 的任务与上下文 | AI 产出 | 人工审核与修改（采纳／改写／否决） |
|---|---|---|---|
| 制造与回写手册编写 | 将 kerf 试片测量、JSON 回写重算命令与切片建议整理为现场操作手册 | 产出 `manufacturing-guide.md` 与空载联调检查表 | 待现场上机实测后补充真实设备型号、实测板厚与试片照片 |

## 4. 验证与踩坑记录

- **当前状态**：数字制造文件与公差回写脚本已就绪；实物切割、打印与卡尺实测数据待人工上机完成后补充至本节。

## 5. 可复现源文件清单

- 现场制造与公差回写手册：[manufacturing-guide.md](../fabrication/manufacturing-guide.md)
- 1:1 激光切割图：[birch-mimosa-01-laser.svg](../design/birch-mimosa-01-laser.svg)
- 3D 底座与折纸花瓣源码：[mimosa_base_and_petals.py](../design/mimosa_base_and_petals.py)
- 共享物理环境基线：[context/lab-profile.md](../../../context/lab-profile.md)

## 6. 本节沉淀（反哺技能树与知识库）

- **把“试片梳”直接焊进主生成脚本**：无需单独找第三方 kerf 测试文件，每次生成切割图时自动在板材边角排入 5 档试片梳，大幅降低真实执行公差校准的心理门槛。
