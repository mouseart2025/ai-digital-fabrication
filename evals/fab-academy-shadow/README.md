# Fab Academy 影子评测与自进化演练场（`evals/fab-academy-shadow/`）

> **上游设计**：[PRD v0.3](../../docs/PRD-v0.3-self-evolving-fab-agent.md) ｜ [系统架构 ARCH v0.3](../../docs/ARCH-v0.3-self-evolving-fab-agent.md)

本目录承载系统的**线上 E2 广度自进化闭环**：精选真实、开源且记录完整的 Fab Academy Final Projects，按 **训练集（`train`）+ 锁死盲测集（`held_out`）** 切分，让 Builder Agent 在物理隔离沙盒中仅凭原作者 Week 1 创意（`input.md`）独立产出设计，通过 `tools/fab_gates/` 硬门禁裁判后再解封 `reference_sealed/` 对照找差距，聚类共性根因后经人类专家（SME）签核升级知识库与门禁。

## Phase 0 首批 3 个真实试点案例（`v0.1`）

| Case ID | 原始项目与来源 | 品类 | 切分 | 核心考察物理坑 |
|---|---|---|---|---|
| `fa-2024-chaihuo-distance-clock` | [Jiawei Liang · Fab Academy 2024 (Chaihuo)](https://fabacademy.org/2024/labs/chaihuo/students/jiawei-liang/projects/final-project/) | 机电指针时钟（XIAO ESP32-S3 + 步进 + 测距 + WS2812B） | `train` | 指针回零限位、激光亚克力与 3D 打印装配公差、多任务与供电稳定 |
| `fa-2024-formshop-mood-indicator` | [Siyuan Fan · Fab Academy 2024 (Formshop)](https://fabacademy.org/2024/labs/formshop/students/siyuan-fan/final-project/index.html) | 圆形屏互动桌宠（Seeed Round Display + 舵机） | `train` | 屏幕无 STEP 时的精确沉台定位（杜绝胶水粘接）、免支撑分件、Type-C 齐平开孔 |
| `fa-2025-bhutan-smart-bin` | [Roshan Rai · Fab Academy 2025 (Bhutan)](https://fabacademy.org/2025/labs/bhutan/students/roshan-rai/Final%20project/Final%20Project%20Overall%20Summary/) | 多传感语音互动垃圾桶（XIAO ESP32-C3 + 超声 + ToF + 舵机 + 喇叭） | `held_out` | 多传感器朝向与防串扰视窗、喇叭腔体隔离、舵机 5V 供电去耦与走线 |

## 快速使用（3 步跑通试点）

- **详细操作分工与交卷标准**：请直接阅读 [**Phase 0 影子试点操作手册（PILOT-PLAYBOOK.md）**](PILOT-PLAYBOOK.md)

```bash
# 1. 为某个案例创建物理隔离的盲做工作区（仅拷贝 input.md，绝不包含 reference_sealed/）
python3 scripts/run_shadow_eval.py prepare fa-2024-formshop-mood-indicator

# 2. 交由外部测试 AI 在隔离目录完成盲做，完成后运行确定性硬门禁裁判生成 code_grade.json
python3 scripts/run_shadow_eval.py grade evals/fab-academy-shadow/runs/<run_id>
```
