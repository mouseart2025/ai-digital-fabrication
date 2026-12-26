#!/usr/bin/env python3
"""Parametric COTS M2 Standoff Boss & PCB Mounting Pipeline for Seeed XIAO / Grove Modules.

Bridges the gap between L2 panel Functional Islands and internal PCB mounting:
  - Reads `mounting_holes.coords_mm` and `solder_clearance_mm` directly from
    `catalog/seeed-cots/*.yaml` (or explicit coordinate specs).
  - Generates watertight analytical SDF standoff bosses with solder-clearance height,
    root-fillet reinforcement, and 3 FDM-tuned fastening modes for Bambu Lab A1 (0.4mm nozzle):
      1. `m2_self_tap`     — Ø5.2 mm OD boss + Ø1.80 mm blind self-tapping bore (M2x6 screw)
      2. `m2_locating_pin` — Ø5.2 mm OD standoff + Ø1.85 mm x 2.0 mm tapered tool-less pin
      3. `m2_heat_insert`  — Ø5.8 mm OD boss + Ø3.20 mm x 4.0 mm heat-set brass insert bore
  - Hooks directly into `SingleSessionBooleanCompiler` (`union_sdf` / `subtract_sdf`)
    so bosses, shells, and panel cutouts materialize in ONE watertight STL session.
  - Provides engineering gates:
      - `verify_boss_floor_thickness`: ensures blind bores never pierce the outer shell
      - `verify_boss_island_clearance`: ensures >= 1.2 mm wall ligament to adjacent cutouts
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np

from tools.fab_cad.functional_islands import (
    FunctionalIsland,
    SingleSessionBooleanCompiler,
    compose_transform_4x4,
)

try:
    import yaml  # type: ignore
except Exception:  # pragma: no cover
    yaml = None  # type: ignore


VALID_BOSS_MODES = ("m2_self_tap", "m2_locating_pin", "m2_heat_insert")

# Default Bambu Lab A1 (0.4mm nozzle) M2 standoff presets (all units mm)
# E3 physical calibration on Bambu Lab A1 (2026-12-25, PLA, 0.20mm, 3 walls):
# metal M2 self-tap verified smoothest at Ø1.85 mm (coupon #85).
BOSS_MODE_DEFAULTS: dict[str, dict[str, float]] = {
    "m2_self_tap": {
        "outer_diameter_mm": 5.2,
        "bore_diameter_mm": 1.85,
        "bore_depth_mm": 4.5,
        "pin_diameter_mm": 0.0,
        "pin_height_mm": 0.0,
        "root_fillet_mm": 0.8,
        "root_embed_mm": 1.2,
    },
    "m2_locating_pin": {
        "outer_diameter_mm": 5.2,
        "bore_diameter_mm": 0.0,
        "bore_depth_mm": 0.0,
        "pin_diameter_mm": 1.85,
        "pin_height_mm": 2.0,
        "root_fillet_mm": 0.8,
        "root_embed_mm": 1.2,
    },
    "m2_heat_insert": {
        "outer_diameter_mm": 5.8,
        "bore_diameter_mm": 3.20,
        "bore_depth_mm": 4.0,
        "pin_diameter_mm": 0.0,
        "pin_height_mm": 0.0,
        "root_fillet_mm": 0.9,
        "root_embed_mm": 1.2,
    },
}


@dataclass(frozen=True)
class MountBossSpec:
    """Single cylindrical standoff boss defined in a board's local coordinate frame.

    Local frame convention:
      - `z = 0.0` is the inner floor/wall mounting plane where the boss base sits.
      - `+Z` points upward toward the PCB underside (`z = standoff_height_mm`).
      - `root_embed_mm` extends below `z = 0` (`-root_embed_mm .. 0`) so the boss
        unions cleanly into curved or flat inner walls with zero floating seams.
    """

    boss_id: str
    cots_id: str
    local_xy_mm: tuple[float, float]
    standoff_height_mm: float
    mode: str = "m2_self_tap"
    outer_diameter_mm: float = 5.2
    bore_diameter_mm: float = 1.85
    bore_depth_mm: float = 4.5
    pin_diameter_mm: float = 0.0
    pin_height_mm: float = 0.0
    root_fillet_mm: float = 0.8
    root_embed_mm: float = 1.2
    transform_4x4: tuple[tuple[float, ...], ...] = (
        (1.0, 0.0, 0.0, 0.0),
        (0.0, 1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    )

    def world_base_xyz(self) -> tuple[float, float, float]:
        T = np.asarray(self.transform_4x4, dtype=np.float64)
        p = T @ np.array([self.local_xy_mm[0], self.local_xy_mm[1], 0.0, 1.0])
        return (round(float(p[0]), 4), round(float(p[1]), 4), round(float(p[2]), 4))

    def world_top_xyz(self) -> tuple[float, float, float]:
        T = np.asarray(self.transform_4x4, dtype=np.float64)
        p = T @ np.array([self.local_xy_mm[0], self.local_xy_mm[1], self.standoff_height_mm, 1.0])
        return (round(float(p[0]), 4), round(float(p[1]), 4), round(float(p[2]), 4))

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["world_base_xyz"] = list(self.world_base_xyz())
        d["world_top_xyz"] = list(self.world_top_xyz())
        return d


@dataclass
class MountBossAssembly:
    """Group of standoff bosses generated for one COTS board instance."""

    instance_id: str
    cots_id: str
    mode: str
    standoff_height_mm: float
    bosses: list[MountBossSpec] = field(default_factory=list)
    source_yaml: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "instance_id": self.instance_id,
            "cots_id": self.cots_id,
            "mode": self.mode,
            "standoff_height_mm": self.standoff_height_mm,
            "source_yaml": self.source_yaml,
            "boss_count": len(self.bosses),
            "bosses": [b.to_dict() for b in self.bosses],
        }


def _mat_to_tuple(T: np.ndarray) -> tuple[tuple[float, ...], ...]:
    return tuple(tuple(round(float(v), 6) for v in row) for row in T)


def load_cots_mounting_holes(yaml_path: str | Path) -> dict[str, Any]:
    """Read `mounting_holes` metadata (`coords_mm`, `solder_clearance_mm`, `diameter_mm`) from a COTS YAML card."""
    p = Path(yaml_path)
    if not p.exists():
        raise FileNotFoundError(f"COTS YAML card not found: {p}")
    if yaml is None:
        raise RuntimeError("PyYAML is required to parse COTS YAML cards")
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    mh = data.get("mounting_holes") or {}
    raw_coords = mh.get("coords_mm") or []
    coords = [(float(pt[0]), float(pt[1])) for pt in raw_coords if isinstance(pt, (list, tuple)) and len(pt) >= 2]
    env = data.get("envelope_mm") or {}
    ck = data.get("connector_keepout") or {}
    raw_sock_xy = ck.get("socket_local_xy_mm") or [-6.0, 0.0]
    sock_xy = (
        (float(raw_sock_xy[0]), float(raw_sock_xy[1]))
        if isinstance(raw_sock_xy, (list, tuple)) and len(raw_sock_xy) >= 2
        else (-6.0, 0.0)
    )
    return {
        "cots_id": str(data.get("id") or p.stem),
        "name": str(data.get("name") or p.stem),
        "sku": str(data.get("sku") or ""),
        "hole_diameter_mm": float(mh.get("diameter_mm", 2.0)),
        "pitch_mm": float(mh.get("pitch_mm", 20.0)),
        "mounting_type": str(mh.get("type") or "through_hole").strip().lower(),
        "max_screw_depth_mm": (
            float(mh["max_screw_depth_mm"]) if mh.get("max_screw_depth_mm") is not None else None
        ),
        "solder_clearance_mm": float(mh.get("solder_clearance_mm", 3.5)),
        "min_front_standoff_mm": (
            float(mh["min_front_standoff_mm"]) if mh.get("min_front_standoff_mm") is not None else None
        ),
        "front_component_protrusion_mm": (
            float(env["front_component_protrusion_mm"])
            if env.get("front_component_protrusion_mm") is not None
            else None
        ),
        "connector_keepout": {
            "type": str(ck.get("type") or ""),
            "face": str(ck.get("face") or ""),
            "orientation": str(ck.get("orientation") or ""),
            "socket_local_xy_mm": sock_xy,
            "socket_height_mm": float(ck.get("socket_height_mm", 7.7)),
            "plug_and_bend_clearance_mm": float(
                ck.get("plug_and_bend_clearance_mm", ck.get("clearance_mm", 18.0))
            ),
        },
        "coords_mm": coords,
        "source_yaml": str(p),
    }


def build_cots_mount_bosses(
    instance_id: str,
    *,
    cots_id: str = "custom_cots",
    coords_mm: Sequence[tuple[float, float]] | None = None,
    cots_yaml: str | Path | None = None,
    T_world_board: np.ndarray | None = None,
    mode: str = "m2_self_tap",
    standoff_height_mm: float | None = None,
    outer_diameter_mm: float | None = None,
    bore_diameter_mm: float | None = None,
    bore_depth_mm: float | None = None,
    root_fillet_mm: float | None = None,
    root_embed_mm: float | None = None,
) -> MountBossAssembly:
    """Build a `MountBossAssembly` from either a COTS YAML card or explicit hole coordinates."""
    if mode not in VALID_BOSS_MODES:
        raise ValueError(f"Invalid boss mode '{mode}'. Expected one of {VALID_BOSS_MODES}.")

    source_yaml = ""
    yaml_solder_clearance = 3.5
    resolved_coords: list[tuple[float, float]] = []

    if cots_yaml is not None:
        info = load_cots_mounting_holes(cots_yaml)
        cots_id = info["cots_id"]
        yaml_solder_clearance = info["solder_clearance_mm"]
        source_yaml = info["source_yaml"]
        resolved_coords = list(info["coords_mm"])

    if coords_mm is not None:
        resolved_coords = [(float(x), float(y)) for x, y in coords_mm]

    if not resolved_coords:
        raise ValueError(
            f"No mounting hole coordinates available for '{instance_id}' ({cots_id}). "
            "Populate `mounting_holes.coords_mm` in the COTS YAML or pass `coords_mm`."
        )

    preset = BOSS_MODE_DEFAULTS[mode]
    h_standoff = float(standoff_height_mm) if standoff_height_mm is not None else max(3.5, yaml_solder_clearance)
    od = float(outer_diameter_mm) if outer_diameter_mm is not None else preset["outer_diameter_mm"]
    b_dia = float(bore_diameter_mm) if bore_diameter_mm is not None else preset["bore_diameter_mm"]
    b_depth = float(bore_depth_mm) if bore_depth_mm is not None else preset["bore_depth_mm"]
    r_fillet = float(root_fillet_mm) if root_fillet_mm is not None else preset["root_fillet_mm"]
    r_embed = float(root_embed_mm) if root_embed_mm is not None else preset["root_embed_mm"]

    if mode != "m2_locating_pin" and b_dia >= od - 1.2:
        raise ValueError(
            f"Boss wall too thin for FDM: outer_diameter_mm={od:.2f} vs bore_diameter_mm={b_dia:.2f} "
            "(require >= 0.6 mm radial wall / >= 1.2 mm diametral margin)."
        )

    T = np.eye(4, dtype=np.float64) if T_world_board is None else np.asarray(T_world_board, dtype=np.float64)
    t_tuple = _mat_to_tuple(T)

    bosses: list[MountBossSpec] = []
    for idx, (hx, hy) in enumerate(resolved_coords, start=1):
        bosses.append(
            MountBossSpec(
                boss_id=f"{instance_id}_boss_{idx}",
                cots_id=cots_id,
                local_xy_mm=(round(hx, 4), round(hy, 4)),
                standoff_height_mm=round(h_standoff, 4),
                mode=mode,
                outer_diameter_mm=round(od, 4),
                bore_diameter_mm=round(b_dia, 4),
                bore_depth_mm=round(b_depth, 4),
                pin_diameter_mm=round(preset["pin_diameter_mm"], 4),
                pin_height_mm=round(preset["pin_height_mm"], 4),
                root_fillet_mm=round(r_fillet, 4),
                root_embed_mm=round(r_embed, 4),
                transform_4x4=t_tuple,
            )
        )

    return MountBossAssembly(
        instance_id=instance_id,
        cots_id=cots_id,
        mode=mode,
        standoff_height_mm=round(h_standoff, 4),
        bosses=bosses,
        source_yaml=source_yaml,
    )


# ---------------------------------------------------------------------------
# Analytical SDF Primitives (Single-Session Compiler Compatible)
# ---------------------------------------------------------------------------

def _world_to_boss_local(
    X: np.ndarray, Y: np.ndarray, Z: np.ndarray, boss: MountBossSpec
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    T = np.asarray(boss.transform_4x4, dtype=np.float64)
    R = T[:3, :3]
    t = T[:3, 3]
    dx = X - t[0]
    dy = Y - t[1]
    dz = Z - t[2]
    lx = R[0, 0] * dx + R[1, 0] * dy + R[2, 0] * dz - boss.local_xy_mm[0]
    ly = R[0, 1] * dx + R[1, 1] * dy + R[2, 1] * dz - boss.local_xy_mm[1]
    lz = R[0, 2] * dx + R[1, 2] * dy + R[2, 2] * dz
    return lx, ly, lz


def _sd_capped_cylinder_z(
    lx: np.ndarray, ly: np.ndarray, lz: np.ndarray, z_min: float, z_max: float, radius: float
) -> np.ndarray:
    r_xy = np.sqrt(lx * lx + ly * ly) - radius
    zc = 0.5 * (z_min + z_max)
    hz = 0.5 * (z_max - z_min)
    dz = np.abs(lz - zc) - hz
    outside = np.sqrt(np.maximum(r_xy, 0.0) ** 2 + np.maximum(dz, 0.0) ** 2)
    inside = np.minimum(np.maximum(r_xy, dz), 0.0)
    return outside + inside


def _sd_tapered_frustum_z(
    lx: np.ndarray,
    ly: np.ndarray,
    lz: np.ndarray,
    z_min: float,
    z_max: float,
    r_bottom: float,
    r_top: float,
) -> np.ndarray:
    """Fast conservative SDF for a vertical frustum (used for root fillet & pin lead-in)."""
    h = max(1e-6, z_max - z_min)
    u = np.clip((lz - z_min) / h, 0.0, 1.0)
    r_at_z = r_bottom + (r_top - r_bottom) * u
    r_xy = np.sqrt(lx * lx + ly * ly) - r_at_z
    zc = 0.5 * (z_min + z_max)
    hz = 0.5 * h
    dz = np.abs(lz - zc) - hz
    outside = np.sqrt(np.maximum(r_xy, 0.0) ** 2 + np.maximum(dz, 0.0) ** 2)
    inside = np.minimum(np.maximum(r_xy, dz), 0.0)
    return outside + inside


def make_boss_solid_sdf(boss: MountBossSpec) -> Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray]:
    """Return analytical SDF for the additive boss body (standoff + root fillet + optional locating pin)."""
    r_outer = boss.outer_diameter_mm * 0.5
    z_bottom = -boss.root_embed_mm
    z_top = boss.standoff_height_mm
    rf = max(0.0, boss.root_fillet_mm)
    pin_r = boss.pin_diameter_mm * 0.5
    pin_h = boss.pin_height_mm

    def sdf(X: np.ndarray, Y: np.ndarray, Z: np.ndarray) -> np.ndarray:
        lx, ly, lz = _world_to_boss_local(X, Y, Z, boss)
        d = _sd_capped_cylinder_z(lx, ly, lz, z_bottom, z_top, r_outer)
        if rf > 0.05:
            d_fillet = _sd_tapered_frustum_z(lx, ly, lz, 0.0, min(rf * 1.4, z_top), r_outer + rf, r_outer)
            d = np.minimum(d, d_fillet)
        if boss.mode == "m2_locating_pin" and pin_r > 0.05 and pin_h > 0.05:
            # Slight top chamfer (0.25mm) for effortless PCB drop-in
            chamfer = min(0.4, pin_h * 0.25)
            d_pin_body = _sd_capped_cylinder_z(lx, ly, lz, z_top - 0.3, z_top + pin_h - chamfer, pin_r)
            d_pin_tip = _sd_tapered_frustum_z(
                lx, ly, lz, z_top + pin_h - chamfer, z_top + pin_h, pin_r, max(0.35, pin_r - 0.25)
            )
            d = np.minimum(d, np.minimum(d_pin_body, d_pin_tip))
        return d

    return sdf


def make_boss_bore_sdf(
    boss: MountBossSpec,
) -> Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray] | None:
    """Return analytical SDF for the subtractive blind bore (or None for `m2_locating_pin`)."""
    if boss.mode == "m2_locating_pin" or boss.bore_diameter_mm <= 0.05 or boss.bore_depth_mm <= 0.05:
        return None
    r_bore = boss.bore_diameter_mm * 0.5
    z_top = boss.standoff_height_mm + 0.6  # Slight top overshoot ensures clean mouth opening
    z_bot = boss.standoff_height_mm - boss.bore_depth_mm

    def sdf(X: np.ndarray, Y: np.ndarray, Z: np.ndarray) -> np.ndarray:
        lx, ly, lz = _world_to_boss_local(X, Y, Z, boss)
        return _sd_capped_cylinder_z(lx, ly, lz, z_bot, z_top, r_bore)

    return sdf


def boss_world_bounds(boss: MountBossSpec) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Conservative world AABB for a single standoff boss."""
    r = boss.outer_diameter_mm * 0.5 + max(0.0, boss.root_fillet_mm) + 0.5
    z_lo = -boss.root_embed_mm - 0.5
    z_hi = boss.standoff_height_mm + max(0.0, boss.pin_height_mm) + 0.5
    cx, cy = boss.local_xy_mm
    T = np.asarray(boss.transform_4x4, dtype=np.float64)
    corners = np.array(
        [
            (T @ np.array([cx + sx, cy + sy, sz, 1.0]))[:3]
            for sx in (-r, r)
            for sy in (-r, r)
            for sz in (z_lo, z_hi)
        ],
        dtype=np.float64,
    )
    return tuple(float(v) for v in corners.min(axis=0)), tuple(float(v) for v in corners.max(axis=0))


def apply_mount_bosses_to_compiler(
    compiler: SingleSessionBooleanCompiler,
    assembly: MountBossAssembly | Sequence[MountBossSpec],
) -> SingleSessionBooleanCompiler:
    """Apply all additive boss bodies first, then all subtractive bores in ONE compiler session."""
    bosses = assembly.bosses if isinstance(assembly, MountBossAssembly) else list(assembly)
    for boss in bosses:
        bmin, bmax = boss_world_bounds(boss)
        compiler.union_sdf(make_boss_solid_sdf(boss), bounds_min=bmin, bounds_max=bmax)
    for boss in bosses:
        bore_fn = make_boss_bore_sdf(boss)
        if bore_fn is not None:
            compiler.subtract_sdf(bore_fn)
    return compiler


# ---------------------------------------------------------------------------
# Engineering Gates (Floor Wall Margin & Island Ligament Clearance)
# ---------------------------------------------------------------------------

def verify_boss_floor_thickness(
    assembly: MountBossAssembly | Sequence[MountBossSpec],
    floor_thickness_mm: float,
    *,
    min_remaining_wall_mm: float = 1.0,
) -> dict[str, Any]:
    """Verify no blind bore pierces or over-thins the underlying enclosure floor/wall.

    If `bore_depth_mm > standoff_height_mm`, the bore penetrates into the floor by
    `penetration = bore_depth_mm - standoff_height_mm`, leaving `floor_thickness_mm - penetration`.
    """
    bosses = assembly.bosses if isinstance(assembly, MountBossAssembly) else list(assembly)
    violations: list[dict[str, Any]] = []
    min_margin = float(floor_thickness_mm)

    for b in bosses:
        if b.mode == "m2_locating_pin" or b.bore_depth_mm <= 0.0:
            continue
        penetration = max(0.0, b.bore_depth_mm - b.standoff_height_mm)
        remaining = float(floor_thickness_mm) - penetration
        min_margin = min(min_margin, remaining)
        if remaining < min_remaining_wall_mm - 1e-6:
            violations.append(
                {
                    "boss_id": b.boss_id,
                    "penetration_mm": round(penetration, 3),
                    "remaining_wall_mm": round(remaining, 3),
                    "required_min_mm": round(min_remaining_wall_mm, 3),
                }
            )

    return {
        "status": "PASS" if not violations else "FAIL",
        "min_remaining_wall_mm": round(min_margin, 3),
        "required_min_mm": round(min_remaining_wall_mm, 3),
        "violations": violations,
    }


def verify_boss_island_clearance(
    assembly: MountBossAssembly | Sequence[MountBossSpec],
    islands: Sequence[FunctionalIsland],
    *,
    min_ligament_mm: float = 1.2,
) -> dict[str, Any]:
    """Verify standoff bosses maintain >= min_ligament_mm clearance from L2 Functional Island cutouts."""
    bosses = assembly.bosses if isinstance(assembly, MountBossAssembly) else list(assembly)
    violations: list[dict[str, Any]] = []

    island_aabbs: list[tuple[FunctionalIsland, np.ndarray, np.ndarray]] = []
    for isl in islands:
        if isl.cutout_solid is None:
            continue
        box = isl.cutout_solid
        T = np.asarray(box.transform_4x4, dtype=np.float64)
        hx, hy, hz = box.size_xyz_mm[0] * 0.5, box.size_xyz_mm[1] * 0.5, box.size_xyz_mm[2] * 0.5
        cx, cy, cz = box.local_center_mm
        corners = np.array(
            [
                (T @ np.array([cx + sx, cy + sy, cz + sz, 1.0]))[:3]
                for sx in (-hx, hx)
                for sy in (-hy, hy)
                for sz in (-hz, hz)
            ],
            dtype=np.float64,
        )
        island_aabbs.append((isl, corners.min(axis=0), corners.max(axis=0)))

    for b in bosses:
        bmin_t, bmax_t = boss_world_bounds(b)
        # Strip the 0.5mm padding added by boss_world_bounds
        bmin = np.asarray(bmin_t, dtype=np.float64) + 0.5
        bmax = np.asarray(bmax_t, dtype=np.float64) - 0.5
        for isl, imin, imax in island_aabbs:
            gap = np.maximum(0.0, np.maximum(bmin - imax, imin - bmax))
            sep = float(np.linalg.norm(gap))
            if sep < min_ligament_mm - 1e-6:
                violations.append(
                    {
                        "boss_id": b.boss_id,
                        "island_id": isl.instance_id,
                        "clearance_mm": round(sep, 3),
                        "required_min_mm": round(min_ligament_mm, 3),
                    }
                )

    return {
        "status": "PASS" if not violations else "FAIL",
        "required_min_mm": round(min_ligament_mm, 3),
        "violations": violations,
    }


def verify_boss_pcb_contact(
    assembly: MountBossAssembly | Sequence[MountBossSpec],
    pcb_hole_world_xyz: Sequence[tuple[float, float, float]],
    *,
    max_gap_mm: float = 0.25,
    max_radial_offset_mm: float = 0.25,
) -> dict[str, Any]:
    """Hard gate: verify every COTS PCB mounting ear sits flush and coaxial on its standoff boss tip.

    Catches the two classic silent assembly defects:
      1. Floating PCB (air gap between boss tip and PCB mating face > max_gap_mm)
      2. Rotated/misaligned hole pattern (e.g. placing Grove 20x20 bosses at (±10,0) instead of (0,±10))
    """
    bosses = assembly.bosses if isinstance(assembly, MountBossAssembly) else list(assembly)
    holes = [np.asarray(pt, dtype=np.float64) for pt in pcb_hole_world_xyz]
    violations: list[dict[str, Any]] = []
    matches: list[dict[str, Any]] = []

    if len(bosses) != len(holes):
        violations.append(
            {
                "reason": "boss_hole_count_mismatch",
                "boss_count": len(bosses),
                "pcb_hole_count": len(holes),
            }
        )

    unused = set(range(len(holes)))
    max_normal = 0.0
    max_radial = 0.0

    for b in bosses:
        if not unused:
            break
        top = np.asarray(b.world_top_xyz(), dtype=np.float64)
        T = np.asarray(b.transform_4x4, dtype=np.float64)
        axis = T[:3, 2]
        axis_norm = float(np.linalg.norm(axis))
        if axis_norm > 1e-9:
            axis = axis / axis_norm
        else:
            axis = np.array([0.0, 0.0, 1.0], dtype=np.float64)

        best_idx = min(unused, key=lambda idx: float(np.linalg.norm(holes[idx] - top)))
        unused.remove(best_idx)
        delta = holes[best_idx] - top
        normal_gap = abs(float(np.dot(delta, axis)))
        radial_vec = delta - float(np.dot(delta, axis)) * axis
        radial_offset = float(np.linalg.norm(radial_vec))

        max_normal = max(max_normal, normal_gap)
        max_radial = max(max_radial, radial_offset)

        rec = {
            "boss_id": b.boss_id,
            "boss_top_xyz": [round(float(v), 3) for v in top],
            "pcb_hole_xyz": [round(float(v), 3) for v in holes[best_idx]],
            "normal_gap_mm": round(normal_gap, 3),
            "radial_offset_mm": round(radial_offset, 3),
        }
        matches.append(rec)

        if normal_gap > max_gap_mm + 1e-6 or radial_offset > max_radial_offset_mm + 1e-6:
            violations.append(
                {
                    **rec,
                    "max_gap_mm": round(max_gap_mm, 3),
                    "max_radial_offset_mm": round(max_radial_offset_mm, 3),
                }
            )

    return {
        "status": "PASS" if not violations else "FAIL",
        "max_normal_gap_mm": round(max_normal, 3),
        "max_radial_offset_mm": round(max_radial, 3),
        "max_allowed_gap_mm": round(max_gap_mm, 3),
        "max_allowed_radial_mm": round(max_radial_offset_mm, 3),
        "matches": matches,
        "violations": violations,
    }


def verify_connector_keepout(
    instance_id: str,
    *,
    socket_face: str,
    available_clearance_mm: float,
    required_clearance_mm: float = 18.0,
    has_passthrough_aperture: bool = False,
    aperture_size_mm: tuple[float, float] | None = None,
    min_aperture_mm: tuple[float, float] = (10.0, 14.0),
) -> dict[str, Any]:
    """Hard gate: verify Grove HY2.0-4P (or similar vertical) connector has unobstructed plug & bend clearance.

    Catches the physical assembly defect where a front-facing Grove 4P socket butts directly
    against a closed front panel (< 18 mm clearance) so the Grove cable cannot plug in.
    Passes if EITHER:
      1. `available_clearance_mm >= required_clearance_mm` (default 18.0 mm for HY2.0-4P plug + wire bend), OR
      2. `has_passthrough_aperture=True` AND (if `aperture_size_mm` is given) the cutout is >= `min_aperture_mm`.
    """
    face_norm = socket_face.strip().lower()
    violations: list[dict[str, Any]] = []

    aperture_ok = False
    if has_passthrough_aperture:
        if aperture_size_mm is None:
            aperture_ok = True
        else:
            aw, ah = sorted((float(aperture_size_mm[0]), float(aperture_size_mm[1])))
            mw, mh = sorted((float(min_aperture_mm[0]), float(min_aperture_mm[1])))
            aperture_ok = (aw >= mw - 1e-6) and (ah >= mh - 1e-6)
            if not aperture_ok:
                violations.append(
                    {
                        "instance_id": instance_id,
                        "reason": "passthrough_aperture_too_small",
                        "socket_face": face_norm,
                        "aperture_size_mm": [round(float(aperture_size_mm[0]), 2), round(float(aperture_size_mm[1]), 2)],
                        "required_min_aperture_mm": [round(float(min_aperture_mm[0]), 2), round(float(min_aperture_mm[1]), 2)],
                    }
                )

    clearance_ok = float(available_clearance_mm) >= float(required_clearance_mm) - 1e-6
    if not clearance_ok and not aperture_ok:
        violations.append(
            {
                "instance_id": instance_id,
                "reason": "insufficient_plug_and_bend_clearance",
                "socket_face": face_norm,
                "available_clearance_mm": round(float(available_clearance_mm), 2),
                "required_clearance_mm": round(float(required_clearance_mm), 2),
                "fix_hint": (
                    "Open a >=10x14mm plug pass-through window in front of the HY2.0-4P socket, "
                    "use a rear-socket module, or increase cavity clearance to >=18mm."
                ),
            }
        )

    return {
        "status": "PASS" if not violations else "FAIL",
        "instance_id": instance_id,
        "socket_face": face_norm,
        "available_clearance_mm": round(float(available_clearance_mm), 2),
        "required_clearance_mm": round(float(required_clearance_mm), 2),
        "has_passthrough_aperture": bool(has_passthrough_aperture),
        "aperture_ok": aperture_ok,
        "violations": violations,
    }


def _sd_capsule_2d(
    px: np.ndarray, py: np.ndarray, ax: float, ay: float, bx: float, by: float, r: float
) -> np.ndarray:
    """Exact 2D capsule SDF from (ax, ay) to (bx, by) with stroke half-width r."""
    pax = px - ax
    pay = py - ay
    bax = bx - ax
    bay = by - ay
    denom = max(1e-9, bax * bax + bay * bay)
    h = np.clip((pax * bax + pay * bay) / denom, 0.0, 1.0)
    dx = pax - bax * h
    dy = pay - bay * h
    return np.sqrt(dx * dx + dy * dy) - r


# Bold 7-segment stroke layout in normalized [0..1] x [0..1] box (x left->right, y bottom->top)
_SEVEN_SEG_LINES: dict[str, tuple[tuple[float, float, float, float], ...]] = {
    "0": ((0, 1, 1, 1), (1, 1, 1, 0), (1, 0, 0, 0), (0, 0, 0, 1)),
    "1": ((0.55, 1, 0.55, 0), (0.25, 0.82, 0.55, 1)),
    "2": ((0, 1, 1, 1), (1, 1, 1, 0.5), (1, 0.5, 0, 0.5), (0, 0.5, 0, 0), (0, 0, 1, 0)),
    "3": ((0, 1, 1, 1), (1, 1, 1, 0), (0.1, 0.5, 1, 0.5), (0, 0, 1, 0)),
    "4": ((0, 1, 0, 0.5), (0, 0.5, 1, 0.5), (1, 1, 1, 0)),
    "5": ((1, 1, 0, 1), (0, 1, 0, 0.5), (0, 0.5, 1, 0.5), (1, 0.5, 1, 0), (1, 0, 0, 0)),
    "6": ((1, 1, 0, 1), (0, 1, 0, 0), (0, 0, 1, 0), (1, 0, 1, 0.5), (1, 0.5, 0, 0.5)),
    "7": ((0, 1, 1, 1), (1, 1, 0.35, 0)),
    "8": ((0, 1, 1, 1), (1, 1, 1, 0), (1, 0, 0, 0), (0, 0, 0, 1), (0, 0.5, 1, 0.5)),
    "9": ((1, 0, 1, 1), (1, 1, 0, 1), (0, 1, 0, 0.5), (0, 0.5, 1, 0.5), (0, 0, 1, 0)),
}


def _make_embossed_digits_sdf(
    text: str,
    center_x: float,
    center_y: float,
    *,
    z_base: float = 0.0,
    relief_height_mm: float = 0.9,
    digit_w_mm: float = 3.2,
    digit_h_mm: float = 5.2,
    char_gap_mm: float = 1.3,
    stroke_w_mm: float = 0.85,
) -> Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray]:
    """Analytical SDF for crisp FDM-printable raised numerals on top of z = z_base."""
    chars = [ch for ch in text if ch in _SEVEN_SEG_LINES]
    n = len(chars)
    total_w = n * digit_w_mm + max(0, n - 1) * char_gap_mm
    x_start = center_x - 0.5 * total_w
    y_start = center_y - 0.5 * digit_h_mm
    r = stroke_w_mm * 0.5

    segments: list[tuple[float, float, float, float]] = []
    for ci, ch in enumerate(chars):
        ox = x_start + ci * (digit_w_mm + char_gap_mm)
        for ax, ay, bx, by in _SEVEN_SEG_LINES[ch]:
            segments.append(
                (
                    ox + ax * digit_w_mm,
                    y_start + ay * digit_h_mm,
                    ox + bx * digit_w_mm,
                    y_start + by * digit_h_mm,
                )
            )

    z_min = z_base - 0.35
    z_max = z_base + relief_height_mm
    zc = 0.5 * (z_min + z_max)
    hz = 0.5 * (z_max - z_min)

    def sdf(X: np.ndarray, Y: np.ndarray, Z: np.ndarray) -> np.ndarray:
        d2 = np.full_like(X, 1e6, dtype=np.float64)
        for ax, ay, bx, by in segments:
            d2 = np.minimum(d2, _sd_capsule_2d(X, Y, ax, ay, bx, by, r))
        dz = np.abs(Z - zc) - hz
        outside = np.sqrt(np.maximum(d2, 0.0) ** 2 + np.maximum(dz, 0.0) ** 2)
        inside = np.minimum(np.maximum(d2, dz), 0.0)
        return outside + inside

    return sdf


def build_m2_calibration_coupon(
    out_stl: Path,
    *,
    bore_diameters_mm: Sequence[float] = (1.75, 1.80, 1.85, 1.90),
    plate_thickness_mm: float = 2.4,
    standoff_height_mm: float = 4.5,
    spacing_mm: float = 13.0,
    voxel_mm: float = 0.25,
) -> dict[str, Any]:
    """Generate a 10-minute Phase 0 M2 self-tap calibration coupon STL with raised diameter labels.

    Each boss is labeled directly in front with bold raised 2-digit decimal markings
    (e.g. `75`, `80`, `85`, `90` for 1.75–1.90 mm), plus a 45-degree chamfered corner
    on the smallest-bore end and 1..N tactile dots on the back edge for unambiguous reading.
    """
    n = len(bore_diameters_mm)
    total_w = (n - 1) * spacing_mm + 15.0
    total_d = 22.0
    x0 = -0.5 * (n - 1) * spacing_mm
    boss_y = 3.2
    label_y = -5.6
    pip_y = 8.8

    compiler = SingleSessionBooleanCompiler(prefer_manifold3d=False)

    # Base coupon plate: z in [-plate_thickness_mm, 0.0]
    from tools.fab_cad.functional_islands import OrientedBox

    plate = OrientedBox(
        role="mount",
        local_center_mm=(0.0, 0.0, -plate_thickness_mm * 0.5),
        size_xyz_mm=(total_w, total_d, plate_thickness_mm),
        transform_4x4=_mat_to_tuple(np.eye(4, dtype=np.float64)),
    )
    compiler.union_box(plate)

    # 45-degree orientation chamfer on the front-left corner (smallest-bore end)
    x_left = -0.5 * total_w
    y_front = -0.5 * total_d
    chamfer_mm = 3.5

    def _corner_chamfer_sdf(X: np.ndarray, Y: np.ndarray, Z: np.ndarray) -> np.ndarray:
        # Subtract half-space where (X - x_left) + (Y - y_front) < chamfer_mm
        d_plane = ((X - x_left) + (Y - y_front) - chamfer_mm) * 0.70710678
        dz = np.abs(Z - (-0.5 * plate_thickness_mm)) - (0.5 * plate_thickness_mm + 1.0)
        return np.maximum(d_plane, dz)

    compiler.subtract_sdf(_corner_chamfer_sdf)

    bosses: list[MountBossSpec] = []
    labels: list[str] = []
    for idx, dia in enumerate(bore_diameters_mm):
        bx = x0 + idx * spacing_mm
        asm = build_cots_mount_bosses(
            f"cal_{idx+1}",
            cots_id="m2_calibration_coupon",
            coords_mm=[(bx, boss_y)],
            mode="m2_self_tap",
            standoff_height_mm=standoff_height_mm,
            bore_diameter_mm=float(dia),
            bore_depth_mm=standoff_height_mm + 0.5,
        )
        bosses.extend(asm.bosses)

        # Bold raised 2-digit decimal label (e.g. 1.75 -> "75", 1.80 -> "80")
        frac = int(round((float(dia) % 1.0) * 100.0))
        label_str = f"{frac:02d}"
        labels.append(label_str)
        compiler.union_sdf(
            _make_embossed_digits_sdf(label_str, bx, label_y),
            bounds_min=(bx - 5.5, label_y - 3.8, -0.5),
            bounds_max=(bx + 5.5, label_y + 3.8, 1.4),
        )

        # Tactile index dots (1..N) behind each boss as secondary orientation cue
        dot_count = idx + 1
        dot_pitch = 2.2
        dot_x0 = bx - 0.5 * (dot_count - 1) * dot_pitch
        for di in range(dot_count):
            dx_pos = dot_x0 + di * dot_pitch

            def _make_pip(cx: float, cy: float) -> Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray]:
                return lambda X, Y, Z: _sd_capped_cylinder_z(X - cx, Y - cy, Z, -0.35, 0.8, 0.65)

            compiler.union_sdf(
                _make_pip(dx_pos, pip_y),
                bounds_min=(dx_pos - 1.0, pip_y - 1.0, -0.5),
                bounds_max=(dx_pos + 1.0, pip_y + 1.0, 1.2),
            )

    apply_mount_bosses_to_compiler(compiler, bosses)
    res = compiler.compile_to_stl(
        out_stl,
        voxel_mm=voxel_mm,
        max_grid_dim=220,
        header_text="AI-Fab M2 Self-Tap Calibration Coupon (Labeled)",
    )
    res["bore_diameters_mm"] = [float(d) for d in bore_diameters_mm]
    res["labels"] = labels
    res["plate_xy_mm"] = [round(total_w, 2), round(total_d, 2)]
    return res
