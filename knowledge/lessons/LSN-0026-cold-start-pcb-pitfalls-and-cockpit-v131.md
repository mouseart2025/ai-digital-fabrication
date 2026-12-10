---
id: LSN-0026
title: 新用户冷启动实战踩坑（KiCad 焊盘坐标系、双层换层布线、级联网名与驾驶舱 v1.3.1）
type: lesson
source_experiments: []
source_projects:
  - projects/01-fab-genome/guide/index.html
skills:
  - FA-06-electronics-design
  - FA-08-embedded-programming
  - FA-15-system-integration
applies_to_process:
  - pcb-design
  - embedded
  - system-integration
applies_to_hardware:
  - xiao-esp32s3
  - led-ws2812b-5050
  - encoder-ec11
applies_to_tools:
  - kicad-cli
  - fab-cockpit
lifecycle: draft
evidence: E2
created: 2026-12-10
last_reused: 2026-12-10
supersedes: []
---

# LSN-0026｜新用户冷启动实战踩坑（KiCad 焊盘坐标系、双层换层布线与驾驶舱 v1.3.1）

## 一句话经验

在第三方客户端（WorkBuddy + 轻量模型 DS v4.1 Flash）从零克隆本仓库执行新项目冷启动时，结构、原理图与 C++ SIL 全绿，但 2 层圆形 PCB 暴露了 4 类高频硬伤（焊盘原点堆叠、器件重叠、只用 F.Cu 硬挤且飞出板外、非 45° 斜线），同时反查出驾驶舱白底白字按钮与缺圆柱参考壳 2 个底座 Bug——已全部收编进 `kicad_gate.py` 诊断引擎与 `build_cockpit.py` v1.3.1。

## 来源与上下文

- 实测场景：模拟外部新用户通过 WorkBuddy + DeepSeek v4.1 Flash 从 GitHub 克隆仓库，从零完成桌面番茄钟原型（`03-desk-pomodoro`：XIAO ESP32-S3 + EC11 旋钮 + 8 颗 WS2812B 环形灯 + Ø66mm 圆形 2 层 PCB + 12 件 STL）。
- 实测结果：`validate_repo.py` 0 错、`dfm_gate.py` 12 件 STL 全 PASS、`kicad_gate.py` 原理图 ERC 0 错、`firmware_gate.py` C++ SIL `38/38` PASS；仅 PCB 报 `54 errors / 13 unconnected / 31 non-45°`。

## 预期与实际

- **预期**：轻量模型读完 `AGENTS.md` 后能直接产出可投板的 2 层圆形 PCB。
- **实际**：虽然模型严格遵守了 6 阶段门禁与 Rule 13 熔断配额、诚实标出“禁止投板”，但在 2 层圆形 PCB 布局与 `pcbnew` 脚本阶段连踩 4 个经典坑；同时在驾驶舱蓝图截图中暴露了 `.tab-btn` 未设 `color: var(--ink)` 导致的白底白字问题，以及 `context_volumes` 仅支持长方体导致 Ø66 圆形 PCB 四角戳出 Ø72 圆柱外壳的问题。
- **结果性质**：第三方客户端真实冷启动端到端数字实测（`E2`）。

## 原始证据

- `kicad_gate.py` 实测 `03-desk-pomodoro.kicad_pcb`：`errors=54`（含 `tracks_crossing=17`、`solder_mask_bridge=14`、`shorting_items=9`、`copper_edge_clearance=4`）、`unconnected=13`、`non_45_count=31`、`B.Cu` 走线数为 `0`。
- 蓝图视觉核查：12 点钟 `LED5` 直接压在 `U1`（XIAO）板身与焊盘上方；6 点钟走线冲出 Ø66mm 圆形板框外。
- 同次测试还实证了两个通用代码坑：① WS2812B 菊花链混用 `LED_k_OUT` 与 `LED_{k+1}_IN` 导致 ERC 报 14 个 `label_dangling`；② C++ 固件先强转 `uint16_t` 再 clamp 导致 `30 - 50 = -20 → 65516` 反向跳变。

## 根因与替代解释

1. **KiCad `pcbnew` 焊盘坐标陷阱**：先调用 `fp.SetPosition()` 再调用 `fp.Add(pad)`，KiCad 会把未变换的局部坐标留在原点，导致整板焊盘堆在 `(0,0)` 附近并瞬间炸出 700+ 条 DRC 错误。
2. **缺少单层拥挤与错误分类诊断**：旧版 `kicad_gate.py` 只返回 `errors` 总数，未输出 `error_breakdown`、`F.Cu / B.Cu` 分层走线计数与根因修复提示，轻量模型看到总数报错后容易盲目微调坐标而不是改布局换层。
3. **驾驶舱 CSS 继承遗漏**：`.tab-btn` / `.step-chip` / `.step-nav button` 未显式声明 `color: var(--ink)`，在部分浅/暗色浏览器默认按钮样式下呈现白底浅字。

## 修复与复测

1. **升级 `tools/fab_gates/kicad_gate.py`**：新增 `error_breakdown`、`layer_routing`（`f_cu_segments / b_cu_segments / via_count`）、`origin_pad_pileup_footprints` 检出，以及 `diagnostic_hints` 根因提示列表（明确点出 `ORIGIN_PAD_PILEUP`、`SINGLE_LAYER_CROWDING`、`OUT_OF_BOARD_OR_EDGE_CLEARANCE`、`COMPONENT_OVERLAP_OR_SHORT`、`NON_45_TRACES`）。
2. **升级 `tools/fab_cockpit/build_cockpit.py`（v1.3.1）**：为 `.tab-btn`、`.step-chip`、`.step-nav button` 显式补齐 `color: var(--ink)`；新增 `makeCylinderBuffers` 支持 `context_volumes[].shape = "cylinder"`（`diameter_mm` / `height_mm`），同步更新 `tools/fab_cockpit/manifest-schema.md` 并重编全部 7 个 `showcase/` 驾驶舱。
3. **同步加固 `AGENTS.md` Rule 11**：将 `Add(pad)` 先于 `SetPosition()`、严禁单层 F.Cu 硬挤与器件重叠写入硬规则。

## 可复用规则

1. **KiCad `pcbnew` 建封装铁律**：程序化建封装时，**必须先在局部坐标系下完成全部 `fp.Add(pad)`，最后再调用 `fp.SetPosition()` 与 `fp.SetOrientationDegrees()`**。
2. **2 层圆形 PCB 布局与换层铁律**：布线前先做器件 Courtyard 碰撞断言（如环形 LED 严禁落入 MCU 投影区）；所有走线必须满足 `hypot(x, y) <= R - 0.8 mm`；出现交叉风险时**主动用过孔切换至 `B.Cu` 走电源或跨线**，禁止把 100% 走线死挤在 `F.Cu` 上，且保持 `0°/45°/90°` 或原生 `(arc ...)`。
3. **级联网名与有符号钳位**：菊花链（WS2812B 等）网络名必须由统一索引函数生成（如 `LED_DATA_{k}`）；嵌入式状态机的减法与范围钳位必须在有符号整数（`int32_t`）域完成后再转无符号类型。
4. **圆形参考壳显式声明圆柱**：凡圆形 PCB 或圆柱外壳，在 `cockpit-manifest.json` 的 `context_volumes` 中使用 `"shape": "cylinder", "diameter_mm": ..., "height_mm": ...`，不再用方框近似。

## 适用与不适用条件

- **适用**：所有基于 `pcbnew` 生成 2 层 PCB（尤其圆形板）的项目、多颗级联 LED 原理图、C++ 嵌入式状态机与 `fab_cockpit` v1.3.1+。
- **不适用**：4 层以上高密阻抗板或非 KiCad EDA 流程。

## 反模式

- 先 `SetPosition()` 再 `Add(pad)` 导致焊盘堆在原点。
- 2 层板只在 `F.Cu` 强行硬拉全部信号与电源线、`B.Cu` 留空 0 条线，甚至把走线拉出圆形板框外。
- 看到 `DRC FAIL` 后盲目微调单段坐标而不改器件站位或换层。

## 资产更新

- 门禁引擎：[tools/fab_gates/kicad_gate.py](../../tools/fab_gates/kicad_gate.py)
- 驾驶舱编译器：[tools/fab_cockpit/build_cockpit.py](../../tools/fab_cockpit/build_cockpit.py) 与 [manifest-schema.md](../../tools/fab_cockpit/manifest-schema.md)
- 协作契约：[AGENTS.md](../../AGENTS.md) Rule 11

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-10 | `03-desk-pomodoro`（WorkBuddy + DS v4.1 Flash 冷启动） | 外部新用户零上下文冷启动 | 精准复现并收编 4 类 PCB 坑 + 2 个驾驶舱 Bug | 升级 `kicad_gate.py`、`build_cockpit.py` v1.3.1 与 `AGENTS.md` Rule 11 |

## 失效与替代

暂无失效项。
