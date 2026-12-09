---
id: REVIEW-0004
title: 阶段知识复盘 04｜Wave 3 & Wave 4 盲测总复盘（pilot-04 ~ pilot-08 连续满分与底座泛化验证）
period: 2026-12-09 ~ 2026-12-10
scope: 汇总 Wave 3（04/05/06）与 Wave 4 全新保留集（07/08）五项端到端盲测成果、跨模型泛化结论、两次系统级工具链修复与双语陈列馆发布
status: completed
created: 2026-12-10
---

# 阶段知识复盘 04｜从单一标杆到 7 项目双语陈列馆：v0.5 底座的跨领域泛化验证

## 本轮输入

- 本轮新增经验卡：
  - [LSN-0021 射频透波、光学视场与声学隔离外壳工程红线](../lessons/LSN-0021-rf-optical-acoustic-enclosure-redlines.md)
  - [LSN-0022 水电干湿分舱、感性负载防干烧保护与机械轴/旋钮人机公差规范](../lessons/LSN-0022-wet-dry-isolation-inductive-load-and-hid-tolerances.md)
  - [LSN-0023 高面数 STL 驾驶舱渲染禁止隔面抽稀与 MkDocs 双语链接规范](../lessons/LSN-0023-high-poly-stl-webgl-cockpit-and-mkdocs-i18n-pitfalls.md)
- 同步更新的基线资产：
  - [evals/fab-academy-shadow/dataset-manifest.yaml](../../evals/fab-academy-shadow/dataset-manifest.yaml)（升级至 `v0.3-wave4`，共 8 道题：4 train / 4 held_out）
  - [tools/fab_cockpit/build_cockpit.py](../../tools/fab_cockpit/build_cockpit.py) + [tools/fab_cockpit/cockpit_i18n.py](../../tools/fab_cockpit/cockpit_i18n.py)（全精度三角面渲染 + 前端现算法线 + 零 CDN 双语切换）
  - [showcase/index.html](../../showcase/index.html)（升级至 7 个双语精选 3D 驾驶舱）

## Wave 3 & Wave 4 五项盲测成绩总览

| 项目 / Run ID | 波次与划分 | 核心物理考纲 | 硬门禁得分 | 关键实测指标 | 在线驾驶舱 |
|---|---|---|---|---|---|
| **`pilot-04-epaper-sign`** | Wave 3 (`train`) | 24 GHz 毫米波 1.7 mm 透波窗 + 电子纸 FPC 保护 + 低功耗门控 | **100 / 100** (首个 v0.5 满分) | 3×STL 水密 · ERC 0 · PCB DRC `0/0` · PlatformIO ESP32-S3 真机编译 PASS + 101 断言 | [showcase/epaper-mmwave-sign](../../showcase/epaper-mmwave-sign/index.html) |
| **`pilot-05-vision-gimbal`** | Wave 3 (`train`) | Grove Vision AI V2 62° FOV 扩口 + 2-DOF 双舵机防干涉与线束 | **100 / 100** | 9×STL 水密 & 全行程 0 干涉 · ERC 0 · PCB DRC `0/0` · 真机编译 PASS | [showcase/vision-ai-gimbal](../../showcase/vision-ai-gimbal/index.html) |
| **`pilot-06-voice-hub`** | Wave 3 (`held_out`) | reSpeaker 四麦声学对位 + 扬声器减振隔离 + BTL 功放硬静音 | **100 / 100** (v0.5 保留集满分) | 5×STL 水密 · ERC 0 · PCB DRC `0/0`（0 锯齿）· 38 处器件丝印外框 | [showcase/voice-hub](../../showcase/voice-hub/index.html) |
| **`pilot-07-smart-planter`** | Wave 4 (`held_out`) | 干湿分舱 ≥6 mm 围堰 + 滴水弯 + 5V 感性水泵续流与防干烧 | **100 / 100** (Wave 4 保留集满分) | 8×STL 水密（25,394 面全精度）· ERC 0 · PCB DRC `0/0`（0 锯齿）· 宿主机单测 | [showcase/smart-planter](../../showcase/smart-planter/index.html) |
| **`pilot-08-macro-knob-deck`** | Wave 4 (`held_out`) | 4×MX 轴 14.2 mm 定位板 + 1U 键距 + EC11 旋钮 + 12° 斜角对齐 USB-C | **100 / 100** (Wave 4 保留集满分) | 8×STL 水密 · ERC 0 · PCB DRC `0/0`（0 锯齿）· 3 层 HID/MIDI + 32 项单测 | [showcase/macro-knob-deck](../../showcase/macro-knob-deck/index.html) |

## 本轮暴露并根治的 2 个系统级管线缺陷

比“拿到 5 个 100 分”更有价值的，是盲测过程反过来帮我们抓出了**工具链自身的两处深层 Bug**并永久修复：

1. **macOS KiCad 9.0.6 `ZONE_FILLER` 段错误（`EXC_BAD_ACCESS` at `0x98`）**：
   - 在 `pilot-04` / `pilot-06` 期间定位到对内存中未落盘 `pcbnew.BOARD()` 直接调用 `ZONE_FILLER` 会触发空指针崩溃；已将 `SaveBoard → LoadBoard → ZONE_FILLER` 防护写入 [LSN-0016](../lessons/LSN-0016-2layer-pcb-grounding-pour-and-dru-rules.md) 与 [AGENTS.md](../../AGENTS.md) 规则 11，随后的 `pilot-07` 与 `pilot-08` 零崩溃一次过关。
2. **驾驶舱高面数 STL 隔面抽稀撕裂 Bug**：
   - 在 `pilot-07` 视觉复检中发现 `build_cockpit.py` 对 `> 8,000` 面 STL 跳步丢弃 50% 三角形导致外壳撕裂；已升级为 100% 保留面片 + 前端实时算面法线（[LSN-0023](../lessons/LSN-0023-high-poly-stl-webgl-cockpit-and-mkdocs-i18n-pitfalls.md)），同时实现零破面与体积下降 23%。

## 制度化改进行动（防止后续遗漏知识沉淀）

- **问题反思**：此前连续跑完 `pilot-04` 至 `pilot-08` 后，成果虽已同步到 `showcase/` 和 `README.md`，但 `knowledge/lessons/` 与 `knowledge/reviews/` 未同步收口，导致“做了项目却没反哺底座”。
- **永久固化**：在 [AGENTS.md](../../AGENTS.md) 中新增**规则 14（项目与盲测收尾强制知识回流闭环）**——今后任何新项目发布进 `showcase/` 或每轮盲测波次结束时，必须同步产出/更新对应的 `LSN-XXXX`、`REVIEW-XXXX` 与 `knowledge/README.md` 索引，否则视为未完成交付。
