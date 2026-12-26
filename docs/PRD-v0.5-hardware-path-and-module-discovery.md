# PRD v0.5｜Stage 0 硬件实现路径分流、AI-Ready 模块主动发现与驾驶舱前移决策体系

- **文档状态**：`Approved（Gate A 已锁定 — 待并行资产合流后进入 Gate B 实现）`
- **目标版本**：`v0.21.0`（体验与上游决策基线，叠加于 `PRD v0.4 / v0.20.0` 架构之上）
- **前置依据**：[PRD v0.4](PRD-v0.4-l1-l2-l3-ssot-and-verification.md)、[驾驶舱数据契约 v2.1](../tools/fab_cockpit/manifest-schema.md)、[AGENTS.md](../AGENTS.md)、`Seeed AI-Ready 硬件资产管线规范 v1.1`
- **日期**：2026-12-25

---

## 1. 背景、核心痛点与战略价值

### 1.1 背景与问题本质
随着 `ai-digital-fabrication` 完成了 200+ 份 COTS 规格卡与 140+ 个带精确端口/交互面/动力输出标定的 3D GLB 资产积累，底层的“硬工程能力”已初步成型。但在真实用户（创客、教师、学生、硬件开发者）从零发起项目的 **Stage 0（首轮需求对话）** 中，仍存在三道导致资产利用率低、后期返工率高的体验断层：

1. **能力盲区（用户不知道库里有什么）**：
   用户习惯按**生活场景与意图**表达需求（如“做个老人跌倒提醒器”“做个自动浇花盆”），而非按芯片或 SKU 检索（如 `MR60FDA2`、`CJWP12`、`105990190`）。如果 AI 不在首轮主动将意图翻译为库内现成模块，用户要么被迫从零造轮子，要么拿到通用却不可落地的“杜邦线+面包板”建议。
2. **路径盲区（早期未明确“免焊积木”还是“自制 PCB”）**：
   不同用户对**工期、焊接门槛、体积上限、成本与可复刻性**的诉求截然不同。若 Stage 0 不显式确认硬件实现路径，AI 往往在无共识前提下擅自决定：给只想当天跑通原型的用户画一块 2 层 KiCad PCB，或给想做超薄桌面产品的用户堆一堆臃肿的 Grove 叠层。
3. **因果倒置（先画炫酷外观、后发现硬件塞不进去）**：
   若 Stage 0 未锁定硬件路线及对应的近似最小电子件包络，Stage 1 画出的超薄/异形概念图到了 Stage 2–3 才发现 Grove 线束弯折走廊（`16–18 mm`）或舵机/水泵体积根本放不下，引发大面积推倒重做。

### 1.2 核心目标（Objectives）
- **O1（低 Token、零幻觉的模块主动发现）**：建立「`< 4 KB` 极简能力目录 + `< 50 ms` 本地 CLI 检索」两级索引体系，让 AI 在 Stage 0 用 **~1.5K tokens**（而非一次性读入 40K tokens 大 JSON）精准命中库内已验证模块（优先 `E3/E2`），同时对库外器件诚实降级。
- **O2（三档硬件路径显式分流）**：在 Stage 0 确立 **免焊积木版（`cots-modular`）** / **定制载板版（`hybrid-carrier`）** / **全自研 PCB 版（`custom-pcb`）** 三条标准路径，与近似最小包络、工期、焊接门槛及 `project.yaml` 硬约束联动。
- **O3（静默预检、只报异常的暗坑拦截）**：在选定模块组合的当下后台静默运行 `bom_preflight.py`（三态宽容：`PASS / WARN / UNKNOWN`），全绿折叠不打扰创意心流，仅在真正撞车（IO 耗尽、I2C 撞地址、供电过载、体积超限、多刚体/朝向互斥）时用通俗语言拦截。
- **O4（轻量级驾驶舱前移决策）**：让 `fab_cockpit` Stage 0 骨架页直接呈现 **选中模块的 3D 实模全家福工作台（带单件面数上限，总 HTML `< 1.5 MB`）+ 路线对比条**，并在 `manufacturing.html` 按硬件路径动态裁剪工艺步骤。

### 1.3 明确的非目标（Non-Goals）
- **不引入云端商城/库存 API 强依赖**：`ai-df` 保持 100% 本地离线可运行；参考价与 SKU 来源于静态 COTS YAML，不做实时电商爬虫或下单接口。
- **不破坏存量 15 个案例与 `cockpit-manifest.json v2.1` 兼容性**：所有新增字段一律为可选（Optional），旧项目零改动继续正常编译。
- **不替用户隐式做高代价决策**：遇到体积与路径冲突、库外器件替代或供电超限时，必须显式呈现权衡让用户拍板，禁止静默降级或编造 SKU。

---

## 2. 系统级因果链分析（设计前必须想透的 6 个关联效应）

| 因果链 | 触发原因 | 若不处理的后果 | 本 PRD 的系统性对策 |
|---|---|---|---|
| **① 硬件路线 → 外观体积下界** | 免焊积木版的 Grove 座 + 18mm 弯折走廊与定制载板版厚度相差 2–3 倍 | Stage 1 概念图超薄惊艳，Stage 3 装不下电子件被迫大改 | Stage 0 按 5mm 取整估算近似包络 `~W×D×H mm` 并作为 Stage 1A 骨架参考下界；若用户目标尺寸小于免焊版下界，当场预警并建议切定制载板版 |
| **② 主动推荐 → 库外器件强行凑数风险** | 强调“优先用库内模块”可能导致 AI 拿不匹配的模块硬凑（如 9g 舵机推重负载） | 方案功能不达标或埋下实物失效隐患 | 建立三级命中分级（`EXACT_CATALOG` / `COMPATIBLE_ALT` / `OUT_OF_CATALOG`），库外器件走诚实降级并写入 `log/catalog-gaps.yaml` 反哺资产采集 |
| **③ 多模块拼装 → 隐性电气与空间冲突** | 用户看到丰富模块后容易叠加过多功能（屏+雷达+舵机+多传感器） | Stage 4 才发现 IO 不够、I2C 撞地址、USB 5V 带不动堵转电流、金属挡雷达 | Stage 0 后台静默运行 `< 50ms` 纯 Python `bom_preflight.py`，三态宽容不强迫补齐全部老 YAML 字段，对高风险品类默认兜底 |
| **④ 需求演进 → 中途升档/降档（A ↔ B ↔ C）** | 用户常先用免焊积木版验证原型，跑通后再升级定制载板版做精装打板，或反向降级 | 切换路径时被迫推倒重来、丢失已有 PRD/状态机/固件逻辑 | 在 `PRD v0.4` Merkle DAG 中将 `$.hardware_mode` 与 `$.bom_slots` 设为受控节点，跨路径切换精准复用 PRD、状态机与不变的外置器件 |
| **⑤ 路径分化 → 驾驶舱信息过载或体积膨胀** | 新手看 Gerber/SMT 会迷茫；Stage 0 塞入过多高面数 GLB 会导致离线 HTML 飙到 10MB+ | 新手被吓退，教室低配电脑打开卡顿 | `fab_cockpit` 按 `hardware_mode` 动态裁剪 `03`/`04` 与 `manufacturing.html`；Stage 0 仅内联选中模块且限制单件面数（`≤ 8,000 tris`），严控总包 `< 1.5 MB` |
| **⑥ 上游底座 → 下游应用策略复用** | `aks-studio` 需限定 54 款教学套件；`fusion-badge-studio` 偏重定制载板打样 | 下游各自重写一套模块检索和预检逻辑，与上游分裂 | `query_catalog.py` 与 `capability_index.json` 支持按 `profile` / `allowlist` 过滤（如 `edu-aks-v2`），下游直接复用同一检索引擎与预检器 |

---

## 3. 核心架构设计

### 3.1 三档硬件实现路径定义（`hardware_mode`）

在项目元数据（`project.yaml` 与 `cockpit-manifest.json`）中新增枚举字段 `hardware_mode`：

| 枚举值 | 中文对外名称 | 核心特征 | 默认适用档位 | Stage 3–5 关键产线变化 |
|---|---|---|---|---|
| `cots-modular` | **免焊积木版** | 100% 现成模块（XIAO + Shield + Grove/扩展板）+ 成品线材直插，**0 焊接** | `starter` | 跳过 KiCad PCB；`03` 节直接展示 3D 实物接线图；`manufacturing.html` 隐藏 Gerber/SMT，突出 3D 打印 + 接线 + SKU 采购 |
| `hybrid-carrier` | **定制载板版** | 现成主控（XIAO 邮票孔/排母）+ 1 块定制 2 层载板 PCB + 外置核心传感器/执行器（屏、雷达、舵机、水泵） | `maker-pro` | 编译 2 层 KiCad 载板 + JLCPCB/Fusion SMT BOM/CPL；大幅削减内部飞线；外壳体积缩减 40%–60% |
| `custom-pcb` | **全自研 PCB 版** | 裸芯片/贴片模组直接布板（2–4 层），仅保留外部人机/机械件的 3D 实模 | `fablab-full` | 启用完整原理图 + 多层 PCB + EasyEDA/KiCad 门禁 + 限流通电与分模块 Bring-up 清单 |

### 3.2 两级低开销能力检索架构（Token 节省 ~96%）

避免让 AI 直接读取完整的 `capability_index.json`（200+ 模块约 120 KB ≈ 40K tokens），拆分为**摘要层 + CLI 检索层**：

1. **一级极简摘要（`catalog/capability_summary.md`，严格 `< 4 KB` / ~1K tokens）**：
   - 由 `scripts/build_capability_index.py` 自动生成，按品类列出可用能力域、模块数量与代表器件（例如：`毫米波雷达 (6)：60GHz 跌倒/呼吸、24GHz 存在/睡眠`），AI 在 Stage 0 首轮即可低成本建立全局视野。
2. **二级按需 CLI 检索（`scripts/query_catalog.py`，`< 50 ms` 纯 Python）**：
   - AI 根据用户意图调用：
     ```bash
     python3 scripts/query_catalog.py --need "fall_detection,epaper,battery" --mode cots-modular --profile general --top 10
     ```
   - 仅返回最匹配的 8–10 条结构化 JSON（`< 3 KB` / `< 1K tokens`），支持按 `evidence_level`（`E3 > E2 > E1`）与 `mode_fit` 自动排序，未来扩至 1,000+ 模块也不增加对话上下文开销。
3. **标签维护策略（85% 自动推导 + 前 30 王牌手工覆盖）**：
   - `build_capability_index.py` 默认根据现有 COTS YAML 的 `category`、`bus`、`ports`、`envelope_mm` 自动推导能力标签，**不强制修改 206 份存量 YAML**；
   - 新增轻量覆写文件 `catalog/capability_overrides.yaml`，仅对前 30 款高频王牌模块（XIAO 全系、MR60 雷达、ePaper、Wio Terminal、总线舵机、水泵等）精标场景关键词与推荐理由。

### 3.3 Stage 0 轻量组合预检器（`tools/fab_gates/bom_preflight.py`）

在用户确认 Stage 0 模块组合前自动在后台静默运行，采用 **`PASS / WARN / UNKNOWN` 三态宽容机制**（存量 YAML 缺失电流或 I2C 地址字段时记 `UNKNOWN`，不误报阻断；对高风险品类如舵机、水泵、继电器、WS2812/2813 灯带、雷达启用内置品类级默认规则兜底），覆盖 6 项检查：

1. **`PREFLIGHT-PIN-01`（引脚与接口余量）**：统计数字/模拟/PWM/UART/SPI 占用，超限时自动建议加扩展板（如 `grove-16ch-pwm-pca9685`、`grove-shield-xiao`）或切换主控。
2. **`PREFLIGHT-I2C-01`（I2C 地址冲突）**：检测默认 I2C 地址重叠（如双 `0x3C` 或双 `0x68`），提示改地址或加多路复用器。
3. **`PREFLIGHT-PWR-01`（供电电压与峰值电流）**：累加峰值电流并识别感性/大电流负载，超过主控板载稳压或 USB-5V 建议值时强制提示独立供电与隔离。
4. **`PREFLIGHT-ENV-01`（近似最小体积下界校验）**：按 `hardware_mode` 估算近似最小包络（按 **5 mm 取整**并标注 `~` 前缀，避免“假精确”误导），当用户期望尺寸明显小于估算值时触发 `WARN` 并量化展示升级定制载板版可压缩的体积。
5. **`PREFLIGHT-PHYS-01`（物理朝向与多刚体提醒）**：汇总 `active_face`（屏幕/镜头/雷达/光学窗/透气孔）、`mechanical_outputs`（舵机轴/水嘴/振动面）及多刚体 SKU（如 `100067882` SCS0009 含 2 刚体），提前注入 Stage 1 骨架约束。
6. **`PREFLIGHT-TRUST-01`（模型可信度透明）**：汇总 `E3/E2 官方 CAD`、`E1 代理模` 与 `OUT_OF_CATALOG` 占比，提前告知首件打样需卡尺复核的项。

---

## 4. 对话体验与驾驶舱交互设计

### 4.1 Stage 0 对话引导范式（渐进披露 + 不打断创意心流）

写入 `AGENTS.md` 与 `START-YOUR-PROJECT.md` 的 Stage 0 交互契约遵循 **“隐式推断、只报异常、快速进入 Stage 1 看概念图”** 原则：

1. **静默查库 + 惊喜揭盲**：先读 `capability_summary.md` 并调 `query_catalog.py`，用自然语言把用户意图翻译为 2–4 个核心能力槽位，主动推荐库内带精确 3D 实模的现成方案。
2. **路线自适应识别（避免多余反问）**：
   - 用户原话已含明确信号（“课堂/免焊/明天演示” → 直接锁 `cots-modular`；“画板/嘉立创/Fusion SMT/邮票孔” → 直接锁 `hybrid-carrier` 或 `custom-pcb`）时，**不再多问一轮**，直接推进并在驾驶舱留切换入口；
   - 用户未表态工艺偏好时，**默认按 `cots-modular`（免焊积木版）推进**；
   - 仅当触发 **体积硬冲突**（如期望厚度 `< 免焊版估算厚度`）、**外设过多**（`> 5` 个独立模块走线杂乱）或 **明确要求小批量/精装成品** 时，主动弹出简洁二选一对比，建议升档 `hybrid-carrier`（定制载板版）。
3. **异常驱动的预检展示**：`bom_preflight.py` 全绿时仅用 1 句带过（不罗列 6 条工程术语）；仅把 `WARN/FAIL` 翻译成人话抛给用户确认，随后立刻进入 Stage 1 生成 3 张概念图，保住 WOW-first 体验节奏。

### 4.2 驾驶舱（`fab_cockpit`）前移适配（零破坏扩展 `v2.1 → v2.2`）

在 `cockpit-manifest.json` 中新增以下**全部可选**字段：

```json
{
  "hardware_mode": "cots-modular",
  "hardware_path_comparison": [
    {
      "mode": "cots-modular",
      "label": "免焊积木版（已选）",
      "approx_envelope_mm": [95, 60, 30],
      "envelope_note": "基于模块体积与线束弯折系数估算，精确尺寸在 Stage 1 骨架锁定",
      "est_bom_usd": 38.5,
      "soldering": "0 焊接",
      "lead_time": "1 天跑通",
      "selected": true
    },
    {
      "mode": "hybrid-carrier",
      "label": "定制载板版",
      "approx_envelope_mm": [75, 50, 15],
      "est_bom_usd": 31.0,
      "soldering": "Fusion/JLCPCB SMT",
      "lead_time": "4–5 天",
      "selected": false
    }
  ],
  "bom_slots": [
    {
      "slot": "核心主控",
      "selected_model": "xiao-esp32c6",
      "sku": "113991254",
      "evidence_level": "E2_cad_verified",
      "reason": "Wi-Fi 6 / BLE / Zigbee，与 Grove Shield 免焊直插",
      "alternatives": ["xiao-esp32c3", "xiao-esp32s3"]
    }
  ],
  "bom_preflight": {
    "status": "WARN",
    "checks": [
      {"code": "PREFLIGHT-PWR-01", "level": "warn", "msg": "水泵峰值电流偏高，建议外接独立 5V/1A 供电"}
    ]
  }
}
```

**驾驶舱界面与资源预算硬约束**：
1. **Section `00`（精简路线卡 + 异常折叠预检）**：
   - 顶部紧凑展示当前选定路线（含“切换路线”说明）与 `hardware_path_comparison` 近似包络对比；
   - `bom_preflight` 全绿时仅显示 1 枚 `✓ 电气与空间预检通过` 折叠徽章，仅当存在 `WARN/FAIL` 时自动展开异常卡片；
   - `bom_slots` 备选池（`alternatives[]`）**只渲染轻量文字参数对比，绝不内联备选模型的 3D 网格**。
2. **Section `02`（Stage 0 轻量 3D 实模全家福工作台）**：
   - 当 `stage == 0` 且尚无 `parts` 时，自动将 `bom_slots` 中已选中的 `cots_model` 按 1:1 真实毫米比例平铺在 WebGL 工作台，并叠画当前路线的半透明近似包围盒虚框；
   - **离线体积硬红线**：`glb_mesh_loader.py` 为 Stage 0 工作台启用 `stage0_max_tris = 8000` 保护（超面数官方模型在 Stage 0 自动抽稀或降级为带端口/交互面标注的包络体），确保 Stage 0 单文件离线 `index.html` **`< 1.5 MB`**、编译耗时 **`< 1.5 s`**、普通笔记本/平板流畅 60 FPS。
3. **`manufacturing.html`（按 `hardware_mode` 动态裁剪）**：
   - `cots-modular`：自动隐藏 PCB Gerber 与 SMT 贴片卡片，置顶「3D 打印清单 + Grove 接线步序 + 一键采购 SKU 表」。
   - `hybrid-carrier` / `custom-pcb`：完整展开 PCB 蓝图、PBR 3D 板卡预览、JLCPCB/Fusion SMT BOM/CPL 与限流通电检查单。

### 4.3 与 `PRD v0.4` Merkle DAG 的衔接（中途换道不返工）
在 `tools/fab_ssot/dag.py` 中新增两条顶层路径规则：
- **`$.hardware_mode` 变更**（如 `cots-modular` → `hybrid-carrier`）：失效 `l1_chassis`、`l2_islands`、`l3_shell`、`pcb`、`wiring`、`cockpit`；**保留命中复用** `prd`、状态机、外置传感器/执行器选型及应用层固件逻辑。
- **`$.bom_slots[*].selected_model` 变更**（如 `xiao-esp32c6` → `xiao-esp32c3` 同封装替换）：仅失效 `bom`、`pinmap`、`firmware`、`cockpit`；若新旧模块 `bbox_zup_mm` 与 `ports` 兼容，**保留复用** `l1_chassis`、`l2_islands`、`l3_shell`（外壳一刀不动）。

---

## 5. 质量检视与验收标准（独立断言体系）

新增 7 项必过验收用例（涵盖功能、对抗反例与资源预算）：

| 用例 ID | 验收场景 | 期望行为 |
|---|---|---|
| `POS-IDX-01` | 编译 `capability_index.json` 与 `capability_summary.md` | 0 报错；`capability_summary.md < 4 KB`；`query_catalog.py` 单次查询耗时 `< 50 ms` 且返回 `< 3 KB` |
| `NEG-DISC-01` | 需求明确要求“课堂 2 小时免焊接完成” | Stage 0 自动锁定 `cots-modular`，不额外反问且严禁默认生成 `custom-pcb` |
| `NEG-DISC-02` | 用户选 `cots-modular` 但要求整机厚度 `≤ 12 mm`（小于免焊估算下界 `~30 mm`） | `PREFLIGHT-ENV-01` 输出 `WARN` 并量化建议切换 `hybrid-carrier` |
| `NEG-PREFLIGHT-01` | BOM 含 2 个同地址 `0x3C` I2C 器件 + 1 个高电流舵机仅接 XIAO 3.3V | `PREFLIGHT-I2C-01` 与 `PREFLIGHT-PWR-01` 双双命中；对缺电流字段的普通无源模块记 `UNKNOWN` 不误报 |
| `NEG-OOC-01` | 需求包含库外器件（如“微型蠕动泵”） | 标为 `OUT_OF_CATALOG` 并写入 `catalog-gaps.yaml`，严禁伪造不存在的 Seeed SKU |
| `POS-PERF-01` | Stage 0 骨架页包含 6 个选中 COTS 模块（含 2 个高面数官方 STEP GLB） | 生成的离线 `index.html < 1.5 MB`，编译耗时 `< 1.5 s` |
| `POS-COMPAT-01` | 对存量 15 个驾驶舱案例执行 `build_cockpit.py` + `validate_catalog.py` | 存量 15 案例零回归、0 errors；新 Stage 0 案例 `manufacturing.html` 按 `hardware_mode` 正确裁剪 |

---

## 6. 分阶段实施路线（Gate 评审节奏）

待当前 200+ Seeed AI-Ready 资产采集波次合流收口后，按 3 个独立可验收的 Gate 推进：

| 阶段 | 核心交付物 | 退出判据（Exit Criteria） | 预计工作量 |
|---|---|---|---|
| **Gate A（已锁定）** | PRD v0.5 定稿（含 UX/资源优化与 3 项核心决策锁定） | 本文档锁版 | 已完成 |
| **Gate B（底座与契约）** | `scripts/build_capability_index.py` + `scripts/query_catalog.py` + `catalog/capability_summary.md` + `catalog/capability_overrides.yaml` + `tools/fab_gates/bom_preflight.py` + `AGENTS.md` / `START-YOUR-PROJECT.md` Stage 0 契约更新 | `POS-IDX-01`、`NEG-PREFLIGHT-01`、`NEG-DISC-02` 全部单测 PASS；`validate_catalog.py` 0 errors | 1–1.5 天 |
| **Gate C（驾驶舱联动）** | `tools/fab_cockpit/build_cockpit.py`、`glb_mesh_loader.py`（`stage0_max_tris`）、`subpages.py`、`manifest-schema.md` v2.2 升级 | `POS-PERF-01`、`POS-COMPAT-01` 全通过；在 2 个真实场景（1 个免焊积木版 + 1 个定制载板版）跑通 Stage 0→1 完整体验 | 1.5–2 天 |
| **Gate D（生态反哺）** | `profile` 白名单过滤器对接 `aks-studio`（`edu-aks-v2`）与 `fusion-badge-studio`（`hybrid-carrier`）；`catalog-gaps.yaml` 缺口回流机制 | 下游可直接消费同一份 `capability_index.json`、`query_catalog.py` 与 `bom_preflight.py` | 按需排期 |

---

## 7. Gate A 已锁定决策（2026-12-25 拍板）

1. **三档硬件路径中文对外命名**：锁定为 **免焊积木版**（`cots-modular`）/ **定制载板版**（`hybrid-carrier`）/ **全自研 PCB 版**（`custom-pcb`），通俗直观、零技术黑话，直接用于对话引导与驾驶舱按钮文案。
2. **能力标签维护策略**：锁定为 **85% 脚本规则自动推导 + 前 30 款高频王牌模块独立覆写（`catalog/capability_overrides.yaml`）**，不强制批量改写 206 份存量 COTS YAML，确保长期零维护负担。
3. **Stage 0 默认倾向与自动切档规则**：锁定为 **默认免焊积木版（`cots-modular`）+ 信号驱动自动切档**：
   - 用户明确提及“画板/PCB/嘉立创/Fusion SMT/邮票孔” → 直接锁 `hybrid-carrier` 或 `custom-pcb`，不啰嗦反问；
   - 触发体积硬冲突（期望厚度 `< 免焊估算下界`）、外设过多（`> 5` 个独立模块走线杂乱）或明确要求“小批量/精装成品” → 主动建议升档 `hybrid-carrier` 并给出 `~5mm` 取整的近似尺寸对比；
   - 未提工艺偏好或强调“课堂/比赛/免焊/快速验证” → 静默锁定 `cots-modular` 直接进入 Stage 1，驾驶舱顶栏保留一键切换入口。
