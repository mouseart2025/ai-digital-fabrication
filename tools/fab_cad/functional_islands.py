#!/usr/bin/env python3
"""L2 Parametric Functional Islands & Single-Session Exact Boolean Compiler (PRD v0.4 · Gate C).

Implements the Wave-1 8-part Functional Island library locked at Gate A:
  1. `oled_096`          — 0.96" OLED display window + glass-relief bezel + viewing frustum
  2. `tact_switch_6x6`   — 6x6 tactile switch plunger bore + guide sleeve + actuation travel
  3. `ec11_encoder`      — EC11 rotary encoder bushing bore + anti-rotation slot + knob sweep
  4. `dht20_vent`        — DHT20/SHT40 louvered airflow vent + rear standoffs + airflow corridor
  5. `buzzer_12mm`       — 12 mm piezo buzzer acoustic aperture + retention pocket
  6. `ws2812b_lightpipe` — WS2812B diffused light-pipe window + rear LED pocket + optical cone
  7. `usbc_port`         — 14.2x8.4 mm molded USB-C overmold cutout + 18 mm plug corridor
  8. `grove_4pin`        — 10.2x6.6 mm Grove 4-pin buckle cutout + 16 mm cable bend corridor

Any COTS kind outside the Wave-1 8-part registry is explicitly returned as
`status="unverified_island"` (never silently faked).

Every island derives `cutout_solid`, `mount_solid`, `keepout_solid`, and
`allowed_contact_zone` from ONE rigid transform:
    T_world_feature = T_world_module @ T_module_feature

Single-Session Boolean Rule (RES-0027 / Bruno Lévy 2025):
  All chained booleans (L3 - L2_cutout + L2_mount + L1_collar) execute inside ONE
  in-memory session (`manifold3d` when installed, or zero-dependency analytical SDF +
  Kuhn Marching Tetrahedra) and materialize binary STL exactly once at the end.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np

from tools.fab_cad.organic_shell import marching_tetrahedra, write_binary_stl

try:
    import manifold3d  # type: ignore

    HAS_MANIFOLD3D = True
except Exception:
    manifold3d = None  # type: ignore
    HAS_MANIFOLD3D = False


@dataclass(frozen=True)
class IslandSpec:
    kind: str
    display_name: str
    cutout_xy_mm: tuple[float, float]
    mount_xy_mm: tuple[float, float]
    recess_depth_mm: float
    keepout_depth_mm: float
    mount_flange_wall_mm: float = 2.0
    requires_aperture_probe: bool = True
    notes: str = ""


WAVE1_ISLAND_SPECS: dict[str, IslandSpec] = {
    "oled_096": IslandSpec(
        kind="oled_096",
        display_name='OLED 0.96" Display Island',
        cutout_xy_mm=(25.0, 14.0),
        mount_xy_mm=(29.0, 29.5),
        recess_depth_mm=2.2,
        keepout_depth_mm=20.0,
        mount_flange_wall_mm=2.2,
        requires_aperture_probe=True,
        notes="Includes 0.6 mm glass-stress-relief lip; never clamp OLED glass directly.",
    ),
    "tact_switch_6x6": IslandSpec(
        kind="tact_switch_6x6",
        display_name="6x6 Tactile Switch Island",
        cutout_xy_mm=(4.2, 4.2),
        mount_xy_mm=(8.0, 8.0),
        recess_depth_mm=3.5,
        keepout_depth_mm=8.0,
        mount_flange_wall_mm=1.8,
        requires_aperture_probe=True,
        notes="Plunger pass-through + rear travel stop.",
    ),
    "ec11_encoder": IslandSpec(
        kind="ec11_encoder",
        display_name="EC11 Rotary Encoder Island",
        cutout_xy_mm=(7.4, 7.4),
        mount_xy_mm=(15.0, 16.5),
        recess_depth_mm=6.5,
        keepout_depth_mm=22.0,
        mount_flange_wall_mm=2.4,
        requires_aperture_probe=True,
        notes="Ø7.2 mm bushing + anti-rotation lug + front knob sweep clearance.",
    ),
    "dht20_vent": IslandSpec(
        kind="dht20_vent",
        display_name="DHT20/SHT40 Airflow Vent Island",
        cutout_xy_mm=(12.0, 8.0),
        mount_xy_mm=(20.0, 16.0),
        recess_depth_mm=2.5,
        keepout_depth_mm=12.0,
        mount_flange_wall_mm=2.0,
        requires_aperture_probe=True,
        notes="Direct ambient airflow window isolated from MCU heat.",
    ),
    "buzzer_12mm": IslandSpec(
        kind="buzzer_12mm",
        display_name="12 mm Buzzer Acoustic Port Island",
        cutout_xy_mm=(5.0, 5.0),
        mount_xy_mm=(13.4, 13.4),
        recess_depth_mm=4.5,
        keepout_depth_mm=15.0,
        mount_flange_wall_mm=2.0,
        requires_aperture_probe=True,
        notes="Central acoustic emission bore + Ø12.4 mm rear retention pocket.",
    ),
    "ws2812b_lightpipe": IslandSpec(
        kind="ws2812b_lightpipe",
        display_name="WS2812B Light-Pipe Window Island",
        cutout_xy_mm=(6.0, 6.0),
        mount_xy_mm=(10.0, 10.0),
        recess_depth_mm=2.5,
        keepout_depth_mm=15.0,
        mount_flange_wall_mm=1.8,
        requires_aperture_probe=True,
        notes="Optical window + rear LED alignment pocket.",
    ),
    "usbc_port": IslandSpec(
        kind="usbc_port",
        display_name="USB-C Molded Overmold Port Island",
        cutout_xy_mm=(14.2, 8.4),
        mount_xy_mm=(17.5, 11.5),
        recess_depth_mm=3.0,
        keepout_depth_mm=18.0,
        mount_flange_wall_mm=2.0,
        requires_aperture_probe=True,
        notes="Matches 14.0x8.2x18.0 mm molded USB-C plug swept corridor (COTS-PORT-01).",
    ),
    "grove_4pin": IslandSpec(
        kind="grove_4pin",
        display_name="Grove 4-Pin Connector Island",
        cutout_xy_mm=(10.2, 6.6),
        mount_xy_mm=(13.5, 9.8),
        recess_depth_mm=4.0,
        keepout_depth_mm=16.0,
        mount_flange_wall_mm=2.0,
        requires_aperture_probe=True,
        notes="Matches 9.5x6.0x16.0 mm Grove straight + cable bend corridor (COTS-PORT-01).",
    ),
}


@dataclass(frozen=True)
class OrientedBox:
    """Analytical rigid-transformed box primitive (local center + full size + 4x4 world matrix)."""

    role: str  # "cutout" | "mount" | "keepout" | "allowed_contact_zone"
    local_center_mm: tuple[float, float, float]
    size_xyz_mm: tuple[float, float, float]
    transform_4x4: tuple[tuple[float, ...], ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "local_center_mm": list(self.local_center_mm),
            "size_xyz_mm": list(self.size_xyz_mm),
            "transform_4x4": [list(r) for r in self.transform_4x4],
        }


@dataclass
class FunctionalIsland:
    instance_id: str
    kind: str
    datum: str
    status: str  # "verified_wave1" | "unverified_island"
    transform_4x4: tuple[tuple[float, ...], ...]
    cutout_solid: OrientedBox | None = None
    mount_solid: OrientedBox | None = None
    keepout_solid: OrientedBox | None = None
    allowed_contact_zone: OrientedBox | None = None
    spec: dict[str, Any] | None = None
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "instance_id": self.instance_id,
            "kind": self.kind,
            "datum": self.datum,
            "status": self.status,
            "transform_4x4": [list(r) for r in self.transform_4x4],
            "cutout_solid": self.cutout_solid.to_dict() if self.cutout_solid else None,
            "mount_solid": self.mount_solid.to_dict() if self.mount_solid else None,
            "keepout_solid": self.keepout_solid.to_dict() if self.keepout_solid else None,
            "allowed_contact_zone": self.allowed_contact_zone.to_dict() if self.allowed_contact_zone else None,
            "spec": self.spec,
            "note": self.note,
        }


# ---------------------------------------------------------------------------
# Rigid 4x4 Transform Helpers (Single-Transform SSOT)
# ---------------------------------------------------------------------------

def compose_transform_4x4(
    translation_mm: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> np.ndarray:
    """Build 4x4 rigid transform T = Trans(t) @ Rz @ Ry @ Rx."""
    rx, ry, rz = [math.radians(float(a)) for a in rotation_deg]
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    R = np.array(
        [
            [cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
            [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
            [-sy, cy * sx, cy * cx],
        ],
        dtype=np.float64,
    )
    T = np.eye(4, dtype=np.float64)
    T[:3, :3] = R
    T[:3, 3] = np.array(translation_mm, dtype=np.float64)
    return T


def _mat_to_tuple(T: np.ndarray) -> tuple[tuple[float, ...], ...]:
    return tuple(tuple(round(float(v), 6) for v in row) for row in T)


def build_functional_island(
    instance_id: str,
    kind: str,
    datum: str,
    T_world_module: np.ndarray,
    T_module_feature: np.ndarray | None = None,
    *,
    panel_thickness_mm: float = 4.0,
) -> FunctionalIsland:
    """Construct an L2 Functional Island from a single transform T_world_feature = T_world_module @ T_module_feature."""
    T_feat = T_world_module @ (T_module_feature if T_module_feature is not None else np.eye(4, dtype=np.float64))
    t_tuple = _mat_to_tuple(T_feat)
    spec = WAVE1_ISLAND_SPECS.get(kind.lower().strip())
    if spec is None:
        return FunctionalIsland(
            instance_id=instance_id,
            kind=kind,
            datum=datum,
            status="unverified_island",
            transform_4x4=t_tuple,
            note=(
                f"Kind '{kind}' is outside Wave-1 8-part Functional Island registry "
                f"({sorted(WAVE1_ISLAND_SPECS.keys())}); explicitly marked unverified_island."
            ),
        )

    cw, ch = spec.cutout_xy_mm
    mw, mh = spec.mount_xy_mm
    outward = max(4.0, panel_thickness_mm * 0.5)
    inward = max(panel_thickness_mm + 4.0, spec.recess_depth_mm + 4.0)
    cut_depth = outward + inward

    # Local frame: z=0 on outer panel surface, +Z outward, -Z into enclosure interior.
    # Extend cleanly along local Z (+outward / -inward) so curved organic shells are pierced
    # cleanly without ever bloating XY cutout dimensions.
    cutout = OrientedBox(
        role="cutout",
        local_center_mm=(0.0, 0.0, (outward - inward) * 0.5),
        size_xyz_mm=(cw, ch, cut_depth),
        transform_4x4=t_tuple,
    )
    mount = OrientedBox(
        role="mount",
        local_center_mm=(0.0, 0.0, -(panel_thickness_mm * 0.5 + spec.recess_depth_mm * 0.5)),
        size_xyz_mm=(mw, mh, panel_thickness_mm + spec.recess_depth_mm),
        transform_4x4=t_tuple,
    )
    keepout = OrientedBox(
        role="keepout",
        local_center_mm=(0.0, 0.0, spec.keepout_depth_mm * 0.5),
        size_xyz_mm=(cw, ch, spec.keepout_depth_mm),
        transform_4x4=t_tuple,
    )
    allowed_contact = OrientedBox(
        role="allowed_contact_zone",
        local_center_mm=(0.0, 0.0, -panel_thickness_mm),
        size_xyz_mm=(mw + 1.0, mh + 1.0, spec.recess_depth_mm + 1.0),
        transform_4x4=t_tuple,
    )
    return FunctionalIsland(
        instance_id=instance_id,
        kind=spec.kind,
        datum=datum,
        status="verified_wave1",
        transform_4x4=t_tuple,
        cutout_solid=cutout,
        mount_solid=mount,
        keepout_solid=keepout,
        allowed_contact_zone=allowed_contact,
        spec=asdict(spec),
        note=spec.notes,
    )


# ---------------------------------------------------------------------------
# L2 Viewing-Frustum / Aperture Occlusion Probe (catches NEG-ISLAND-01)
# ---------------------------------------------------------------------------

def verify_island_aperture_clear(
    island: FunctionalIsland,
    shell_tris: np.ndarray,
    *,
    probe_back_mm: float = 8.0,
    probe_front_mm: float = 12.0,
    edge_inset_mm: float = 0.6,
) -> dict[str, Any]:
    """Verify an island's cutout aperture is genuinely open through the panel (not a sticker on solid wall)."""
    if island.status != "verified_wave1" or island.cutout_solid is None:
        return {
            "status": "UNVERIFIED",
            "instance_id": island.instance_id,
            "detail": f"Island '{island.instance_id}' is not a verified Wave-1 island.",
        }

    T = np.asarray(island.transform_4x4, dtype=np.float64)
    R = T[:3, :3]
    origin_w = T[:3, 3]
    u_w = R[:, 0]
    v_w = R[:, 1]
    n_w = R[:, 2]  # outward normal (+Z in feature local frame)

    cw, ch, _ = island.cutout_solid.size_xyz_mm
    hw = max(0.2, cw * 0.5 - edge_inset_mm)
    hh = max(0.2, ch * 0.5 - edge_inset_mm)
    grid = [
        (0.0, 0.0),
        (-hw, -hh), (0.0, -hh), (hw, -hh),
        (-hw, 0.0), (hw, 0.0),
        (-hw, hh), (0.0, hh), (hw, hh),
    ]

    v0 = shell_tris[:, 0, :]
    e1 = shell_tris[:, 1, :] - v0
    e2 = shell_tris[:, 2, :] - v0
    total_len = probe_back_mm + probe_front_mm

    occluded = 0
    first_hit_xyz: list[float] | None = None
    for ou, ov in grid:
        ray_o = origin_w + ou * u_w + ov * v_w - probe_back_mm * n_w
        pvec = np.cross(n_w, e2)
        det = np.einsum("ij,ij->i", e1, pvec)
        m = np.abs(det) > 1e-9
        if not np.any(m):
            continue
        inv_det = np.zeros_like(det)
        inv_det[m] = 1.0 / det[m]
        tvec = ray_o - v0
        u = np.einsum("ij,ij->i", tvec, pvec) * inv_det
        m &= (u >= -1e-6) & (u <= 1.0 + 1e-6)
        if not np.any(m):
            continue
        qvec = np.cross(tvec, e1)
        v = np.einsum("ij,j->i", qvec, n_w) * inv_det
        m &= (v >= -1e-6) & (u + v <= 1.0 + 1e-6)
        if not np.any(m):
            continue
        t = np.einsum("ij,ij->i", e2, qvec) * inv_det
        m &= (t >= 0.0) & (t <= total_len)
        if np.any(m):
            occluded += 1
            if first_hit_xyz is None:
                t_min = float(np.min(t[m]))
                pt = ray_o + t_min * n_w
                first_hit_xyz = [round(float(x), 2) for x in pt]

    if occluded > 0:
        return {
            "status": "FAIL",
            "instance_id": island.instance_id,
            "kind": island.kind,
            "occluded_rays": occluded,
            "total_rays": len(grid),
            "hit_xyz_mm": first_hit_xyz,
            "detail": (
                f"Island '{island.instance_id}' ({island.kind}) aperture occluded: "
                f"{occluded}/{len(grid)} frustum rays hit solid panel at {first_hit_xyz} "
                "(missing real boolean cutout)."
            ),
        }
    return {
        "status": "PASS",
        "instance_id": island.instance_id,
        "kind": island.kind,
        "occluded_rays": 0,
        "total_rays": len(grid),
        "hit_xyz_mm": None,
        "detail": f"Island '{island.instance_id}' ({island.kind}) aperture 9/9 rays clear.",
    }


# ---------------------------------------------------------------------------
# Single-Session Exact Boolean Compiler (manifold3d or Zero-Dep Analytical SDF)
# ---------------------------------------------------------------------------

def _sd_oriented_box(
    X: np.ndarray, Y: np.ndarray, Z: np.ndarray, box: OrientedBox
) -> np.ndarray:
    """Exact Euclidean signed distance field to an arbitrary rigid-transformed OrientedBox."""
    T = np.asarray(box.transform_4x4, dtype=np.float64)
    R = T[:3, :3]
    t = T[:3, 3]
    # World -> local: p_local = R^T @ (p_world - t) - local_center
    dx = X - t[0]
    dy = Y - t[1]
    dz = Z - t[2]
    lx = R[0, 0] * dx + R[1, 0] * dy + R[2, 0] * dz - box.local_center_mm[0]
    ly = R[0, 1] * dx + R[1, 1] * dy + R[2, 1] * dz - box.local_center_mm[1]
    lz = R[0, 2] * dx + R[1, 2] * dy + R[2, 2] * dz - box.local_center_mm[2]

    hx, hy, hz = box.size_xyz_mm[0] * 0.5, box.size_xyz_mm[1] * 0.5, box.size_xyz_mm[2] * 0.5
    qx = np.abs(lx) - hx
    qy = np.abs(ly) - hy
    qz = np.abs(lz) - hz
    outside = np.sqrt(np.maximum(qx, 0.0) ** 2 + np.maximum(qy, 0.0) ** 2 + np.maximum(qz, 0.0) ** 2)
    inside = np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0.0)
    return outside + inside


def _box_to_manifold(box: OrientedBox) -> Any:
    """Create a manifold3d.Manifold cube transformed into world coordinates."""
    sx, sy, sz = box.size_xyz_mm
    m = manifold3d.Manifold.cube([sx, sy, sz], center=True)
    T = np.asarray(box.transform_4x4, dtype=np.float64).copy()
    local_shift = np.eye(4, dtype=np.float64)
    local_shift[:3, 3] = np.array(box.local_center_mm, dtype=np.float64)
    M = (T @ local_shift)[:3, :]
    return m.transform(M.tolist())


class SingleSessionBooleanCompiler:
    """Chained CSG compiler that executes all operations in ONE in-memory session and exports STL once.

    Supports both rigid-transformed `OrientedBox` primitives (L2 Functional Islands)
    and arbitrary analytical L3 organic SDF callables + half-space clamshell splits
    (`union_sdf`, `subtract_sdf`, `clip_halfspace`). When only box operations are
    present and `manifold3d` is installed, uses `manifold3d`; whenever organic SDF
    or half-space operations are present, executes the entire chain in one unified
    analytical SDF + Kuhn Marching Tetrahedra + Simulation of Simplicity session.
    """

    def __init__(self, prefer_manifold3d: bool = True) -> None:
        self._ops: list[tuple[str, Any]] = []
        self._sdf_bounds: list[tuple[tuple[float, float, float], tuple[float, float, float]]] = []
        self._islands: list[FunctionalIsland] = []
        self._has_non_box_ops: bool = False
        self._prefer_manifold = bool(prefer_manifold3d and HAS_MANIFOLD3D)

    @property
    def engine(self) -> str:
        if self._prefer_manifold and not self._has_non_box_ops:
            return "manifold3d"
        return "single_session_sdf_kuhn"

    def union_box(self, box: OrientedBox) -> "SingleSessionBooleanCompiler":
        self._ops.append(("union_box", box))
        return self

    def subtract_box(self, box: OrientedBox) -> "SingleSessionBooleanCompiler":
        self._ops.append(("subtract_box", box))
        return self

    def union_sdf(
        self,
        sdf_fn: Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray],
        bounds_min: tuple[float, float, float] | None = None,
        bounds_max: tuple[float, float, float] | None = None,
    ) -> "SingleSessionBooleanCompiler":
        """Union an arbitrary analytical L3 organic SDF callable `f(X, Y, Z) -> d_mm`."""
        self._has_non_box_ops = True
        self._ops.append(("union_sdf", sdf_fn))
        if bounds_min is not None and bounds_max is not None:
            self._sdf_bounds.append((tuple(float(v) for v in bounds_min), tuple(float(v) for v in bounds_max)))
        return self

    def subtract_sdf(
        self,
        sdf_fn: Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray],
    ) -> "SingleSessionBooleanCompiler":
        """Subtract an arbitrary analytical SDF callable `f(X, Y, Z) -> d_mm`."""
        self._has_non_box_ops = True
        self._ops.append(("subtract_sdf", sdf_fn))
        return self

    def clip_halfspace(
        self,
        normal_xyz: tuple[float, float, float],
        offset_d: float,
    ) -> "SingleSessionBooleanCompiler":
        """Intersect with half-space `n · p - offset_d <= 0` for clean clamshell splits.

        Examples:
          - Lower shell (`z <= seam_z`): `clip_halfspace((0, 0, 1), seam_z)`
          - Upper shell (`z >= seam_z`): `clip_halfspace((0, 0, -1), -seam_z)`
        """
        nx, ny, nz = (float(normal_xyz[0]), float(normal_xyz[1]), float(normal_xyz[2]))
        norm = math.sqrt(nx * nx + ny * ny + nz * nz)
        if norm < 1e-12:
            raise ValueError("clip_halfspace normal_xyz must be non-zero")
        self._has_non_box_ops = True
        self._ops.append(("clip_halfspace", (nx / norm, ny / norm, nz / norm, float(offset_d) / norm)))
        return self

    def apply_island(self, island: FunctionalIsland, *, include_mount: bool = True) -> "SingleSessionBooleanCompiler":
        """Apply an L2 Functional Island (union mount boss first, then subtract through-cutout)."""
        if island.status != "verified_wave1":
            raise ValueError(f"Cannot compile unverified_island '{island.instance_id}' ({island.kind})")
        self._islands.append(island)
        if include_mount and island.mount_solid is not None:
            self.union_box(island.mount_solid)
        if island.cutout_solid is not None:
            self.subtract_box(island.cutout_solid)
        return self

    def check_island_spacing(self, min_ligament_mm: float = 1.2) -> list[str]:
        """Detect overlapping or thin-ligament (< min_ligament_mm) adjacent island cutouts."""
        aabbs: list[tuple[FunctionalIsland, np.ndarray, np.ndarray]] = []
        for isl in self._islands:
            box = isl.cutout_solid
            if box is None:
                continue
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
            aabbs.append((isl, corners.min(axis=0), corners.max(axis=0)))

        warnings: list[str] = []
        for i in range(len(aabbs)):
            isl_a, amin, amax = aabbs[i]
            for j in range(i + 1, len(aabbs)):
                isl_b, bmin, bmax = aabbs[j]
                gap = np.maximum(0.0, np.maximum(amin - bmax, bmin - amax))
                sep = float(np.linalg.norm(gap))
                if sep <= 1e-6:
                    warnings.append(
                        f"Island cutouts '{isl_a.instance_id}' and '{isl_b.instance_id}' overlap "
                        f"(0.00 mm ligament < {min_ligament_mm:.2f} mm); risk of shredding panel wall."
                    )
                elif sep < min_ligament_mm:
                    warnings.append(
                        f"Island cutouts '{isl_a.instance_id}' and '{isl_b.instance_id}' leave thin wall "
                        f"ligament {sep:.2f} mm < {min_ligament_mm:.2f} mm; increase spacing or merge into "
                        f"a single continuous slot."
                    )
        return warnings

    def compile_to_stl(
        self,
        out_stl: Path,
        *,
        bounds_min: tuple[float, float, float] | None = None,
        bounds_max: tuple[float, float, float] | None = None,
        voxel_mm: float = 1.0,
        max_grid_dim: int = 128,
        header_text: str = "AI-Fab Single-Session Boolean",
    ) -> dict[str, Any]:
        """Materialize the final watertight 2-manifold STL exactly once at session end."""
        if not self._ops:
            raise ValueError("SingleSessionBooleanCompiler has 0 operations")

        spacing_warnings = self.check_island_spacing()

        if self._prefer_manifold and not self._has_non_box_ops:
            acc = None
            for op, box in self._ops:
                m = _box_to_manifold(box)
                if acc is None:
                    acc = m
                elif op == "union_box":
                    acc = acc + m
                elif op == "subtract_box":
                    acc = acc - m
            mesh = acc.to_mesh()
            verts = np.asarray(mesh.vert_properties[:, :3], dtype=np.float64)
            faces = np.asarray(mesh.tri_verts, dtype=np.int32)
            write_binary_stl(out_stl, verts, faces, header_text)
            return {
                "engine": self.engine,
                "operations": len(self._ops),
                "triangles": int(len(faces)),
                "spacing_warnings": spacing_warnings,
                "stl": str(out_stl),
            }

        # Zero-dependency single-session analytical SDF + Kuhn Marching Tetrahedra
        if bounds_min is None or bounds_max is None:
            pts: list[np.ndarray] = []
            for bmin, bmax in self._sdf_bounds:
                pts.append(np.asarray(bmin, dtype=np.float64))
                pts.append(np.asarray(bmax, dtype=np.float64))
            for op, payload in self._ops:
                if op in ("union_box", "subtract_box"):
                    box: OrientedBox = payload
                    T = np.asarray(box.transform_4x4, dtype=np.float64)
                    hx, hy, hz = box.size_xyz_mm[0] * 0.5, box.size_xyz_mm[1] * 0.5, box.size_xyz_mm[2] * 0.5
                    cx, cy, cz = box.local_center_mm
                    for sx in (-hx, hx):
                        for sy in (-hy, hy):
                            for sz in (-hz, hz):
                                p_w = T @ np.array([cx + sx, cy + sy, cz + sz, 1.0])
                                pts.append(p_w[:3])
            if not pts:
                raise ValueError(
                    "compile_to_stl requires explicit bounds_min/bounds_max when no box or bounded union_sdf is present"
                )
            arr = np.asarray(pts, dtype=np.float64)
            pad = max(3.0, voxel_mm * 3.0)
            bounds_min = tuple(float(v) for v in (arr.min(axis=0) - pad))
            bounds_max = tuple(float(v) for v in (arr.max(axis=0) + pad))

        shape = tuple(
            max(20, min(int(max_grid_dim), int(round((hi - lo) / voxel_mm)) + 1))
            for lo, hi in zip(bounds_min, bounds_max)
        )
        effective_voxel_mm = round(
            max((hi - lo) / max(1, dim - 1) for lo, hi, dim in zip(bounds_min, bounds_max, shape)),
            4,
        )

        def combined_sdf(X: np.ndarray, Y: np.ndarray, Z: np.ndarray) -> np.ndarray:
            d: np.ndarray | None = None
            for op, payload in self._ops:
                if op == "union_box":
                    db = _sd_oriented_box(X, Y, Z, payload)
                    d = db if d is None else np.minimum(d, db)
                elif op == "subtract_box":
                    db = _sd_oriented_box(X, Y, Z, payload)
                    d = -db if d is None else np.maximum(d, -db)
                elif op == "union_sdf":
                    ds = np.asarray(payload(X, Y, Z), dtype=np.float64)
                    d = ds if d is None else np.minimum(d, ds)
                elif op == "subtract_sdf":
                    ds = np.asarray(payload(X, Y, Z), dtype=np.float64)
                    d = -ds if d is None else np.maximum(d, -ds)
                elif op == "clip_halfspace":
                    nx, ny, nz, od = payload
                    dc = nx * X + ny * Y + nz * Z - od
                    d = dc if d is None else np.maximum(d, dc)
            assert d is not None
            # Simulation of Simplicity: keep grid vertices strictly away from 0-isosurface
            # so float32 STL export never collapses two distinct edge vertices onto one point.
            eps = max(1e-3, 1.5e-3 * voxel_mm)
            return np.where(np.abs(d) < eps, np.where(d >= 0.0, eps, -eps), d)

        verts, faces = marching_tetrahedra(combined_sdf, bounds_min, bounds_max, shape)
        write_binary_stl(out_stl, verts, faces, header_text)
        return {
            "engine": self.engine,
            "operations": len(self._ops),
            "triangles": int(len(faces)),
            "grid_shape": list(shape),
            "effective_voxel_mm": effective_voxel_mm,
            "spacing_warnings": spacing_warnings,
            "stl": str(out_stl),
        }
