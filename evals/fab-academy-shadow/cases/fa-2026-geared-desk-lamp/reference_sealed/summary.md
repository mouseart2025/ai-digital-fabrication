# Sealed Reference｜fa-2026-geared-desk-lamp (HELD_OUT · WAVE 5)

> **封存评分基准**：仅用于盲测结束后对比核验，Builder Agent 严禁读取。

- **考察核心维度**：精密齿轮副中心距与 FDM 侧隙设计 + 霍尔回零与硬限位包络 + 过关节线束防夹 + 电机/LED 双大电流退耦 + v0.6 SIL 实测。
- **关键工程验收点（Ground Truth Checklist）**：
  1. **齿轮传动与自锁**：明确模数 `m ≥ 1.0`、齿数与中心距补偿（`+0.15~0.25 mm`），`motor-1218-n20-worm` 蜗轮自锁配合齿轮副在 `0°–60°` 全行程无结构穿模。
  2. **回零安全与过关节走线**：霍尔传感器触发早于硬限位 `1–2 mm`；灯头供电线通过关节中心孔或独立过线槽并有应力释放。
  3. **v0.6 硬门禁全绿**：全部 STL 严格 2-流形（`open_edges=0`、`non_manifold_edges=0`、`winding_mismatches=0`、`signed_volume > 0`）；KiCad 9 ERC 0 / PCB DRC 0/0 / 完整 GND 铺铜；C++ SIL 宿主机单测真实编译运行 PASS（覆盖回零、限位提前停机与堵转超时保护）。
