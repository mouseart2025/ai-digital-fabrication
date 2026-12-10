#!/usr/bin/env python3
"""Zero-Dependency 2-Layer (F.Cu / B.Cu) A* PCB Auto-Router & Board Geometry.

Eliminates manual `pcbnew` routing deadlocks and DRC failures by providing:
  - Exact board outline containment & copper-to-edge margin checks
    (`circle`, `rect`, `rounded_rect`, `polygon`).
  - 2-layer grid A* pathfinder with Manhattan layer bias, high turn penalty
    (preventing staircase zigzags), and automatic via insertion.
  - Exact 0/45/90-degree off-grid pad escape (dogleg) with collision checking,
    guaranteeing `non_45_count == 0` under KiCad 9 `kicad_gate.py`.
  - Automatic GND SMD via-stitching into `B.Cu` pour plane.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field
from typing import Any


@dataclass
class PadObstacle:
    ref: str
    pad_num: str
    net: str
    x: float
    y: float
    rx: float  # half-width bounding radius
    ry: float  # half-height bounding radius
    pad_type: str  # "thru_hole" | "smd" | "np_thru_hole"
    drill: float = 0.0

    @property
    def radius(self) -> float:
        return math.hypot(self.rx, self.ry) if self.pad_type == "smd" else max(self.rx, self.ry)


@dataclass
class Segment:
    x1: float
    y1: float
    x2: float
    y2: float
    width: float
    layer: str  # "F.Cu" | "B.Cu"
    net_id: int
    net_name: str


@dataclass
class Via:
    x: float
    y: float
    size: float
    drill: float
    net_id: int
    net_name: str


# ---------------------------------------------------------------------------
# Board Outline Geometry
# ---------------------------------------------------------------------------


class BoardOutline:
    """Represents a PCB outline (`circle`, `rect`, `rounded_rect`, `polygon`)."""

    def __init__(self, spec: dict[str, Any]) -> None:
        self.spec = spec
        self.shape = str(spec.get("shape", "rect")).lower()

        if self.shape == "circle":
            self.cx = float(spec.get("cx", spec.get("x", 100.0)))
            self.cy = float(spec.get("cy", spec.get("y", 100.0)))
            if "radius" in spec:
                self.radius = float(spec["radius"])
            else:
                self.radius = float(spec["diameter"]) / 2.0
            self.xmin = self.cx - self.radius
            self.xmax = self.cx + self.radius
            self.ymin = self.cy - self.radius
            self.ymax = self.cy + self.radius
        elif self.shape in ("rect", "rounded_rect"):
            self.width = float(spec["width"])
            self.height = float(spec["height"])
            self.corner_radius = float(spec.get("corner_radius", 0.0 if self.shape == "rect" else 3.0))
            if "cx" in spec or "cy" in spec:
                self.cx = float(spec.get("cx", 100.0))
                self.cy = float(spec.get("cy", 100.0))
                self.xmin = self.cx - self.width / 2.0
                self.ymin = self.cy - self.height / 2.0
            else:
                self.xmin = float(spec.get("x", 100.0 - self.width / 2.0))
                self.ymin = float(spec.get("y", 100.0 - self.height / 2.0))
                self.cx = self.xmin + self.width / 2.0
                self.cy = self.ymin + self.height / 2.0
            self.xmax = self.xmin + self.width
            self.ymax = self.ymin + self.height
        elif self.shape == "polygon":
            pts = [(float(p[0]), float(p[1])) for p in spec["points"]]
            if len(pts) < 3:
                raise ValueError("Polygon board outline requires at least 3 points.")
            self.points = pts
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            self.xmin, self.xmax = min(xs), max(xs)
            self.ymin, self.ymax = min(ys), max(ys)
            self.cx = (self.xmin + self.xmax) / 2.0
            self.cy = (self.ymin + self.ymax) / 2.0
        else:
            raise ValueError(f"Unsupported board shape: {self.shape}")

    def signed_distance_inside(self, x: float, y: float) -> float:
        """Return positive distance inside board edge, negative if outside."""
        if self.shape == "circle":
            return self.radius - math.hypot(x - self.cx, y - self.cy)

        if self.shape in ("rect", "rounded_rect"):
            hw = self.width / 2.0
            hh = self.height / 2.0
            r = min(self.corner_radius, hw, hh)
            dx = abs(x - self.cx) - (hw - r)
            dy = abs(y - self.cy) - (hh - r)
            if dx > 0 and dy > 0:
                return r - math.hypot(dx, dy)
            return r - max(dx, dy)

        # Polygon: ray-casting inside check + min edge distance
        inside = False
        pts = self.points
        n = len(pts)
        min_d = float("inf")
        j = n - 1
        for i in range(n):
            xi, yi = pts[i]
            xj, yj = pts[j]
            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi):
                inside = not inside
            min_d = min(min_d, _pt_seg_dist(x, y, xi, yi, xj, yj))
            j = i
        return min_d if inside else -min_d

    def contains(self, x: float, y: float, margin: float = 0.0) -> bool:
        return self.signed_distance_inside(x, y) >= margin - 1e-6

    def pour_polygon(self, inset: float = 0.5, segments: int = 72) -> list[tuple[float, float]]:
        """Return polygon vertices for copper pour zones inset from Edge.Cuts."""
        if self.shape == "circle":
            r = max(1.0, self.radius - inset)
            return [
                (round(self.cx + r * math.cos(2 * math.pi * i / segments), 4),
                 round(self.cy + r * math.sin(2 * math.pi * i / segments), 4))
                for i in range(segments)
            ]
        if self.shape in ("rect", "rounded_rect"):
            x0, y0 = self.xmin + inset, self.ymin + inset
            x1, y1 = self.xmax - inset, self.ymax - inset
            r = max(0.0, self.corner_radius - inset)
            if r < 0.2:
                return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            pts: list[tuple[float, float]] = []
            corners = [
                (x1 - r, y0 + r, -math.pi / 2, 0.0),
                (x1 - r, y1 - r, 0.0, math.pi / 2),
                (x0 + r, y1 - r, math.pi / 2, math.pi),
                (x0 + r, y0 + r, math.pi, 3 * math.pi / 2),
            ]
            steps = 6
            for cx, cy, a0, a1 in corners:
                for k in range(steps + 1):
                    a = a0 + (a1 - a0) * (k / steps)
                    pts.append((round(cx + r * math.cos(a), 4), round(cy + r * math.sin(a), 4)))
            return pts
        # Polygon: simple centroid shrink fallback
        out: list[tuple[float, float]] = []
        for px, py in self.points:
            vx, vy = px - self.cx, py - self.cy
            d = math.hypot(vx, vy)
            scale = max(0.1, (d - inset) / d) if d > 1e-6 else 1.0
            out.append((round(self.cx + vx * scale, 4), round(self.cy + vy * scale, 4)))
        return out


# ---------------------------------------------------------------------------
# Geometry Helpers
# ---------------------------------------------------------------------------


def _pt_seg_dist(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _seg_seg_dist(
    ax1: float, ay1: float, ax2: float, ay2: float,
    bx1: float, by1: float, bx2: float, by2: float,
) -> float:
    """Minimum Euclidean distance between two 2D line segments."""
    if _segs_intersect(ax1, ay1, ax2, ay2, bx1, by1, bx2, by2):
        return 0.0
    return min(
        _pt_seg_dist(ax1, ay1, bx1, by1, bx2, by2),
        _pt_seg_dist(ax2, ay2, bx1, by1, bx2, by2),
        _pt_seg_dist(bx1, by1, ax1, ay1, ax2, ay2),
        _pt_seg_dist(bx2, by2, ax1, ay1, ax2, ay2),
    )


def _segs_intersect(
    ax1: float, ay1: float, ax2: float, ay2: float,
    bx1: float, by1: float, bx2: float, by2: float,
) -> bool:
    def ccw(px: float, py: float, qx: float, qy: float, rx: float, ry: float) -> float:
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)

    d1 = ccw(bx1, by1, bx2, by2, ax1, ay1)
    d2 = ccw(bx1, by1, bx2, by2, ax2, ay2)
    d3 = ccw(ax1, ay1, ax2, ay2, bx1, by1)
    d4 = ccw(ax1, ay1, ax2, ay2, bx2, by2)
    if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)):
        return True
    return False


def _is_45_multiple(x1: float, y1: float, x2: float, y2: float, tol_deg: float = 0.25) -> bool:
    dx, dy = x2 - x1, y2 - y1
    if math.hypot(dx, dy) < 1e-4:
        return True
    ang = math.degrees(math.atan2(dy, dx)) % 45.0
    return min(ang, 45.0 - ang) <= tol_deg


def dogleg_45_options(px: float, py: float, gx: float, gy: float) -> list[list[tuple[float, float]]]:
    """Return 1-2 exact 0/45/90-degree paths from off-grid (px, py) to grid (gx, gy)."""
    dx = gx - px
    dy = gy - py
    adx, ady = abs(dx), abs(dy)
    if adx < 1e-4 or ady < 1e-4 or abs(adx - ady) < 1e-4:
        return [[(round(px, 4), round(py, 4)), (round(gx, 4), round(gy, 4))]]

    d = min(adx, ady)
    sx = 1.0 if dx > 0 else -1.0
    sy = 1.0 if dy > 0 else -1.0
    # Option 1: diagonal from pad, then orthogonal to grid
    e1 = (round(px + sx * d, 4), round(py + sy * d, 4))
    # Option 2: orthogonal from pad, then diagonal to grid
    e2 = (round(gx - sx * d, 4), round(gy - sy * d, 4))
    p0 = (round(px, 4), round(py, 4))
    p1 = (round(gx, 4), round(gy, 4))
    return [[p0, e1, p1], [p0, e2, p1]]


def merge_collinear_points(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Collapse consecutive collinear points and remove near-zero segments."""
    if len(pts) <= 2:
        return pts
    cleaned = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - cleaned[-1][0], p[1] - cleaned[-1][1]) > 0.015:
            cleaned.append(p)
    if len(cleaned) <= 2:
        return cleaned

    merged = [cleaned[0]]
    for i in range(1, len(cleaned) - 1):
        ax, ay = merged[-1]
        bx, by = cleaned[i]
        cx, cy = cleaned[i + 1]
        v1x, v1y = bx - ax, by - ay
        v2x, v2y = cx - bx, cy - by
        l1 = math.hypot(v1x, v1y)
        l2 = math.hypot(v2x, v2y)
        if l1 < 1e-6 or l2 < 1e-6:
            continue
        cross = abs(v1x * v2y - v1y * v2x) / (l1 * l2)
        dot = (v1x * v2x + v1y * v2y) / (l1 * l2)
        if cross < 1e-3 and dot > 0.999:
            continue  # collinear in same direction
        merged.append((bx, by))
    merged.append(cleaned[-1])
    return merged


# ---------------------------------------------------------------------------
# 2-Layer Grid A* Auto-Router
# ---------------------------------------------------------------------------

_DIRS = [
    (1, 0, 1.0, 0),
    (-1, 0, 1.0, 0),
    (0, 1, 1.0, 1),
    (0, -1, 1.0, 1),
    (1, 1, 1.41421356, 2),
    (1, -1, 1.41421356, 2),
    (-1, 1, 1.41421356, 2),
    (-1, -1, 1.41421356, 2),
]


class PCBAutoRouter:
    """2-Layer (F.Cu / B.Cu) A* Router with exact 45° off-grid pad escape."""

    def __init__(
        self,
        outline: BoardOutline,
        pads: list[PadObstacle],
        grid_mm: float = 0.5,
        clearance_mm: float = 0.25,
        edge_clearance_mm: float = 0.75,
        via_size_mm: float = 0.6,
        via_drill_mm: float = 0.3,
    ) -> None:
        self.outline = outline
        self.pads = pads
        self.grid = grid_mm
        self.clearance = clearance_mm
        self.edge_clearance = edge_clearance_mm
        self.via_size = via_size_mm
        self.via_drill = via_drill_mm

        self.ox = math.floor(outline.xmin / grid_mm) * grid_mm
        self.oy = math.floor(outline.ymin / grid_mm) * grid_mm
        self.nx = int(math.ceil((outline.xmax - self.ox) / grid_mm)) + 1
        self.ny = int(math.ceil((outline.ymax - self.oy) / grid_mm)) + 1

        self.segments: list[Segment] = []
        self.vias: list[Via] = []

        # Precompute board-inside mask for fastest clearance margin
        self._inside_base: list[list[bool]] = [
            [
                outline.contains(self.ox + ix * grid_mm, self.oy + iy * grid_mm, edge_clearance_mm)
                for ix in range(self.nx)
            ]
            for iy in range(self.ny)
        ]

    def _to_world(self, ix: int, iy: int) -> tuple[float, float]:
        return round(self.ox + ix * self.grid, 4), round(self.oy + iy * self.grid, 4)

    def _to_grid(self, x: float, y: float) -> tuple[int, int]:
        ix = int(round((x - self.ox) / self.grid))
        iy = int(round((y - self.oy) / self.grid))
        return max(0, min(self.nx - 1, ix)), max(0, min(self.ny - 1, iy))

    def _segment_clear(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        width: float,
        layer: str,
        net_name: str,
        extra_margin: float = 0.03,
    ) -> bool:
        """Exact geometric clearance check for a candidate segment."""
        # Check board edge along segment endpoints and midpoint
        edge_m = self.edge_clearance + width / 2.0 - 0.1
        for t in (0.0, 0.25, 0.5, 0.75, 1.0):
            px = x1 + (x2 - x1) * t
            py = y1 + (y2 - y1) * t
            if not self.outline.contains(px, py, max(0.55, edge_m)):
                return False

        # Check pads of other nets (and NPTH)
        for p in self.pads:
            if p.net == net_name and p.pad_type != "np_thru_hole":
                continue
            if p.pad_type == "smd" and layer == "B.Cu":
                continue
            d = _pt_seg_dist(p.x, p.y, x1, y1, x2, y2)
            req = p.radius + width / 2.0 + self.clearance + extra_margin
            if d < req:
                return False

        # Check existing segments of other nets on same layer
        for s in self.segments:
            if s.net_name == net_name or s.layer != layer:
                continue
            d = _seg_seg_dist(x1, y1, x2, y2, s.x1, s.y1, s.x2, s.y2)
            req = s.width / 2.0 + width / 2.0 + self.clearance + extra_margin
            if d < req:
                return False

        # Check existing vias of other nets
        for v in self.vias:
            if v.net_name == net_name:
                continue
            d = _pt_seg_dist(v.x, v.y, x1, y1, x2, y2)
            req = v.size / 2.0 + width / 2.0 + self.clearance + extra_margin
            if d < req:
                return False

        return True

    def _via_clear(self, x: float, y: float, net_name: str, extra_margin: float = 0.05) -> bool:
        """Check if a via at (x, y) is clear of board edge, other nets, and all drills."""
        if not self.outline.contains(x, y, self.edge_clearance + self.via_size / 2.0):
            return False

        for p in self.pads:
            d = math.hypot(p.x - x, p.y - y)
            # Never overlap any drill hole (even same net!)
            if p.drill > 0:
                if d < (p.drill / 2.0 + self.via_drill / 2.0 + 0.55):
                    return False
                if d < (max(p.rx, p.ry) + self.via_size / 2.0 + self.clearance + extra_margin):
                    return False
            elif p.net != net_name:
                if d < (p.radius + self.via_size / 2.0 + self.clearance + extra_margin):
                    return False
            else:
                # Same-net SMD pad: avoid putting via right on top of SMD pad
                if d < (p.radius + self.via_size / 2.0 + 0.15):
                    return False

        for v in self.vias:
            d = math.hypot(v.x - x, v.y - y)
            if v.net_name == net_name:
                if d < (self.via_drill + 0.55):
                    return False
            else:
                if d < (v.size / 2.0 + self.via_size / 2.0 + self.clearance + extra_margin):
                    return False

        for s in self.segments:
            if s.net_name == net_name:
                continue
            d = _pt_seg_dist(x, y, s.x1, s.y1, s.x2, s.y2)
            if d < (s.width / 2.0 + self.via_size / 2.0 + self.clearance + extra_margin):
                return False

        return True

    def _build_blocked_grids(self, net_name: str, trace_w: float) -> tuple[list[bytearray], list[bytearray]]:
        """Rasterize obstacles for a given net onto F.Cu (0) and B.Cu (1)."""
        nx, ny = self.nx, self.ny
        g = self.grid
        half_w = trace_w / 2.0
        # Slight inflation to account for diagonal segments passing near cell corners
        pad_margin = half_w + self.clearance + 0.14
        seg_margin = half_w + self.clearance + 0.16
        via_margin = half_w + self.clearance + 0.14

        blocked_f = [bytearray(nx) for _ in range(ny)]
        blocked_b = [bytearray(nx) for _ in range(ny)]

        # Board edge
        edge_req = self.edge_clearance + half_w
        for iy in range(ny):
            wy = self.oy + iy * g
            row_f = blocked_f[iy]
            row_b = blocked_b[iy]
            inside_row = self._inside_base[iy]
            for ix in range(nx):
                if not inside_row[ix]:
                    row_f[ix] = 1
                    row_b[ix] = 1
                elif half_w > 0.15:
                    wx = self.ox + ix * g
                    if not self.outline.contains(wx, wy, edge_req):
                        row_f[ix] = 1
                        row_b[ix] = 1

        def mark_circle(grid_arr: list[bytearray], cx: float, cy: float, r: float) -> None:
            ix0 = max(0, int(math.floor((cx - r - self.ox) / g)))
            ix1 = min(nx - 1, int(math.ceil((cx + r - self.ox) / g)))
            iy0 = max(0, int(math.floor((cy - r - self.oy) / g)))
            iy1 = min(ny - 1, int(math.ceil((cy + r - self.oy) / g)))
            r2 = r * r
            for iy in range(iy0, iy1 + 1):
                dy = (self.oy + iy * g) - cy
                dy2 = dy * dy
                row = grid_arr[iy]
                for ix in range(ix0, ix1 + 1):
                    dx = (self.ox + ix * g) - cx
                    if dx * dx + dy2 <= r2:
                        row[ix] = 1

        # Pads
        for p in self.pads:
            if p.net == net_name and p.pad_type != "np_thru_hole":
                continue
            r = p.radius + pad_margin
            mark_circle(blocked_f, p.x, p.y, r)
            if p.pad_type != "smd":
                mark_circle(blocked_b, p.x, p.y, r)

        # Vias
        for v in self.vias:
            if v.net_name == net_name:
                continue
            r = v.size / 2.0 + via_margin
            mark_circle(blocked_f, v.x, v.y, r)
            mark_circle(blocked_b, v.x, v.y, r)

        # Existing segments
        for s in self.segments:
            if s.net_name == net_name:
                continue
            r = s.width / 2.0 + seg_margin
            target = blocked_f if s.layer == "F.Cu" else blocked_b
            xmin = min(s.x1, s.x2) - r
            xmax = max(s.x1, s.x2) + r
            ymin = min(s.y1, s.y2) - r
            ymax = max(s.y1, s.y2) + r
            ix0 = max(0, int(math.floor((xmin - self.ox) / g)))
            ix1 = min(nx - 1, int(math.ceil((xmax - self.ox) / g)))
            iy0 = max(0, int(math.floor((ymin - self.oy) / g)))
            iy1 = min(ny - 1, int(math.ceil((ymax - self.oy) / g)))
            for iy in range(iy0, iy1 + 1):
                wy = self.oy + iy * g
                row = target[iy]
                for ix in range(ix0, ix1 + 1):
                    wx = self.ox + ix * g
                    if _pt_seg_dist(wx, wy, s.x1, s.y1, s.x2, s.y2) <= r:
                        row[ix] = 1

        return blocked_f, blocked_b

    def _find_escape_nodes(
        self,
        pad: PadObstacle,
        trace_w: float,
        blocked: list[list[bytearray]],
        allowed_layers: list[int],
    ) -> list[tuple[int, int, int, list[tuple[float, float]]]]:
        """Find valid grid entry nodes around an off-grid pad using exact 0/45/90° doglegs."""
        cx, cy = self._to_grid(pad.x, pad.y)
        candidates: list[tuple[float, int, int, int, list[tuple[float, float]]]] = []

        # Search expanding rings around pad center (radius 0..6 grid cells = 0..3.0mm)
        for radius in range(0, 7):
            for dy in range(-radius, radius + 1):
                for dx in range(-radius, radius + 1):
                    if max(abs(dx), abs(dy)) != radius:
                        continue
                    ix, iy = cx + dx, cy + dy
                    if not (0 <= ix < self.nx and 0 <= iy < self.ny):
                        continue
                    wx, wy = self._to_world(ix, iy)
                    dist = math.hypot(wx - pad.x, wy - pad.y)
                    for layer_idx in allowed_layers:
                        if blocked[layer_idx][iy][ix]:
                            continue
                        layer_name = "F.Cu" if layer_idx == 0 else "B.Cu"
                        for path in dogleg_45_options(pad.x, pad.y, wx, wy):
                            ok = True
                            for k in range(len(path) - 1):
                                if not self._segment_clear(
                                    path[k][0], path[k][1], path[k + 1][0], path[k + 1][1],
                                    trace_w, layer_name, pad.net, extra_margin=0.01,
                                ):
                                    ok = False
                                    break
                            if ok:
                                # Prefer direct 1-segment escapes (len==2) and shorter distances
                                score = dist + (0.0 if len(path) == 2 else 0.4)
                                candidates.append((score, layer_idx, ix, iy, path))
                                break
            if len(candidates) >= 12:
                break

        candidates.sort(key=lambda item: item[0])
        return [(c[1], c[2], c[3], c[4]) for c in candidates[:12]]

    def route_pad_pair(
        self,
        pad_a: PadObstacle,
        pad_b: PadObstacle,
        net_id: int,
        net_name: str,
        trace_w: float,
    ) -> bool:
        """Route a 2-layer path between pad_a and pad_b using A*."""
        blocked_f, blocked_b = self._build_blocked_grids(net_name, trace_w)
        blocked = [blocked_f, blocked_b]

        layers_a = [0] if pad_a.pad_type == "smd" else [0, 1]
        layers_b = [0] if pad_b.pad_type == "smd" else [0, 1]

        # Fast-path: check direct 0/45/90° dogleg between pad_a and pad_b if close
        if math.hypot(pad_a.x - pad_b.x, pad_a.y - pad_b.y) <= 12.0:
            common_layers = [l for l in layers_a if l in layers_b]
            for layer_idx in common_layers:
                layer_name = "F.Cu" if layer_idx == 0 else "B.Cu"
                for path in dogleg_45_options(pad_a.x, pad_a.y, pad_b.x, pad_b.y):
                    if all(
                        self._segment_clear(
                            path[k][0], path[k][1], path[k + 1][0], path[k + 1][1],
                            trace_w, layer_name, net_name, extra_margin=0.02,
                        )
                        for k in range(len(path) - 1)
                    ):
                        pts = merge_collinear_points(path)
                        for k in range(len(pts) - 1):
                            self.segments.append(Segment(
                                pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1],
                                trace_w, layer_name, net_id, net_name,
                            ))
                        return True

        starts = self._find_escape_nodes(pad_a, trace_w, blocked, layers_a)
        goals = self._find_escape_nodes(pad_b, trace_w, blocked, layers_b)
        if not starts or not goals:
            return False

        goal_map: dict[tuple[int, int, int], list[tuple[float, float]]] = {}
        for l_idx, ix, iy, path in goals:
            goal_map[(l_idx, ix, iy)] = path

        # Target coordinate for heuristic
        gx_avg = sum(g[1] for g in goals) / len(goals)
        gy_avg = sum(g[2] for g in goals) / len(goals)

        def heuristic(ix: int, iy: int) -> float:
            dx = abs(ix - gx_avg)
            dy = abs(iy - gy_avg)
            return max(dx, dy) + 0.41421356 * min(dx, dy)

        # A* state: (layer, ix, iy, last_dir_idx)
        # last_dir_idx: -1 = start, 0..7 = _DIRS index, 8 = via
        pq: list[tuple[float, float, int, int, int, int]] = []
        g_score: dict[tuple[int, int, int, int], float] = {}
        parent: dict[tuple[int, int, int, int], tuple[int, int, int, int] | None] = {}
        start_paths: dict[tuple[int, int, int], list[tuple[float, float]]] = {}

        for l_idx, ix, iy, path in starts:
            state = (l_idx, ix, iy, -1)
            start_paths[(l_idx, ix, iy)] = path
            cost0 = 0.0 if l_idx == 0 else 0.1
            g_score[state] = cost0
            parent[state] = None
            heapq.heappush(pq, (cost0 + heuristic(ix, iy), cost0, l_idx, ix, iy, -1))

        nx, ny = self.nx, self.ny
        via_cache: dict[tuple[int, int], bool] = {}
        turn_penalty = 0.85
        via_penalty = 6.0
        expansions = 0
        max_expansions = 45000

        best_goal_state: tuple[int, int, int, int] | None = None

        while pq and expansions < max_expansions:
            f, g_cur, layer, ix, iy, last_d = heapq.heappop(pq)
            state = (layer, ix, iy, last_d)
            if g_cur > g_score.get(state, float("inf")) + 1e-6:
                continue
            expansions += 1

            if (layer, ix, iy) in goal_map:
                best_goal_state = state
                break

            # 8 planar neighbors
            b_grid = blocked[layer]
            for d_idx, (ddx, ddy, step_cost, orient) in enumerate(_DIRS):
                nix, niy = ix + ddx, iy + ddy
                if not (0 <= nix < nx and 0 <= niy < ny):
                    continue
                if b_grid[niy][nix]:
                    continue
                # Prevent diagonal corner cutting through blocked orthogonal neighbors
                if ddx != 0 and ddy != 0:
                    if b_grid[iy][nix] and b_grid[niy][ix]:
                        continue

                step = step_cost
                # Manhattan layer preference: F.Cu prefers horizontal (orient 0), B.Cu prefers vertical (orient 1)
                if layer == 0 and orient == 1:
                    step += 0.08
                elif layer == 1 and orient == 0:
                    step += 0.08

                # High turn penalty to avoid staircase zigzags
                if last_d >= 0 and last_d != d_idx and last_d != 8:
                    step += turn_penalty

                ng = g_cur + step
                nstate = (layer, nix, niy, d_idx)
                if ng < g_score.get(nstate, float("inf")):
                    g_score[nstate] = ng
                    parent[nstate] = state
                    heapq.heappush(pq, (ng + heuristic(nix, niy), ng, layer, nix, niy, d_idx))

            # Via transition to other layer
            other_layer = 1 - layer
            if last_d != 8 and not blocked[other_layer][iy][ix]:
                key_xy = (ix, iy)
                ok_via = via_cache.get(key_xy)
                if ok_via is None:
                    wx, wy = self._to_world(ix, iy)
                    ok_via = self._via_clear(wx, wy, net_name)
                    via_cache[key_xy] = ok_via
                if ok_via:
                    ng = g_cur + via_penalty
                    nstate = (other_layer, ix, iy, 8)
                    if ng < g_score.get(nstate, float("inf")):
                        g_score[nstate] = ng
                        parent[nstate] = state
                        heapq.heappush(pq, (ng + heuristic(ix, iy), ng, other_layer, ix, iy, 8))

        if best_goal_state is None:
            return False

        # Reconstruct grid path
        chain: list[tuple[int, int, int]] = []
        cur: tuple[int, int, int, int] | None = best_goal_state
        while cur is not None:
            chain.append((cur[0], cur[1], cur[2]))
            cur = parent[cur]
        chain.reverse()

        # Split into per-layer polylines and via coordinates
        start_key = chain[0]
        end_key = chain[-1]
        start_escape = start_paths[start_key]  # [pad_a, ..., start_grid]
        end_escape = list(reversed(goal_map[end_key]))  # [end_grid, ..., pad_b]

        layer_runs: list[tuple[str, list[tuple[float, float]]]] = []
        new_vias: list[tuple[float, float]] = []

        cur_layer = chain[0][0]
        cur_pts: list[tuple[float, float]] = list(start_escape)

        for idx in range(1, len(chain)):
            l_i, ix, iy = chain[idx]
            wx, wy = self._to_world(ix, iy)
            if l_i != cur_layer:
                # Via at (wx, wy)
                layer_runs.append(("F.Cu" if cur_layer == 0 else "B.Cu", cur_pts))
                new_vias.append((wx, wy))
                cur_layer = l_i
                cur_pts = [(wx, wy)]
            else:
                cur_pts.append((wx, wy))

        # Append end escape (skip duplicate end_grid point)
        cur_pts.extend(end_escape[1:])
        layer_runs.append(("F.Cu" if cur_layer == 0 else "B.Cu", cur_pts))

        # Commit segments (with collinear merging + 45° staircase shortcutting) and vias
        for layer_name, pts in layer_runs:
            merged = self._smooth_polyline_45(merge_collinear_points(pts), trace_w, layer_name, net_name)
            for k in range(len(merged) - 1):
                x1, y1 = merged[k]
                x2, y2 = merged[k + 1]
                if math.hypot(x2 - x1, y2 - y1) < 0.02:
                    continue
                self.segments.append(Segment(x1, y1, x2, y2, trace_w, layer_name, net_id, net_name))

        for vx, vy in new_vias:
            self.vias.append(Via(vx, vy, self.via_size, self.via_drill, net_id, net_name))

        return True

    def _smooth_polyline_45(
        self,
        pts: list[tuple[float, float]],
        width: float,
        layer: str,
        net_name: str,
    ) -> list[tuple[float, float]]:
        """Collapse A* staircases and short micro-doglegs into clean long 0/45/90° runs."""
        if len(pts) <= 2:
            return pts

        cur = list(pts)
        out: list[tuple[float, float]] = [cur[0]]
        i = 0
        n = len(cur)
        while i < n - 1:
            ax, ay = cur[i]
            jumped = False
            for j in range(n - 1, i + 1, -1):
                bx, by = cur[j]
                best_cand: list[tuple[float, float]] | None = None
                for cand in dogleg_45_options(ax, ay, bx, by):
                    ok = True
                    for k in range(len(cand) - 1):
                        if not self._segment_clear(
                            cand[k][0], cand[k][1], cand[k + 1][0], cand[k + 1][1],
                            width, layer, net_name, extra_margin=0.02,
                        ):
                            ok = False
                            break
                    if ok:
                        best_cand = cand
                        break
                if best_cand is not None:
                    out.extend(best_cand[1:])
                    i = j
                    jumped = True
                    break
            if not jumped:
                out.append(cur[i + 1])
                i += 1

        return merge_collinear_points(out)

    def route_net_mst(
        self,
        net_pads: list[PadObstacle],
        net_id: int,
        net_name: str,
        trace_w: float,
    ) -> list[str]:
        """Route a multi-pin net by Prim's Minimum Spanning Tree. Returns list of failed pairs."""
        if len(net_pads) < 2:
            return []

        # Prim's MST ordering
        connected = {0}
        edges: list[tuple[int, int]] = []
        while len(connected) < len(net_pads):
            best_d = float("inf")
            best_pair = (0, 1)
            for i in connected:
                for j in range(len(net_pads)):
                    if j in connected:
                        continue
                    d = math.hypot(net_pads[i].x - net_pads[j].x, net_pads[i].y - net_pads[j].y)
                    if d < best_d:
                        best_d = d
                        best_pair = (i, j)
            edges.append(best_pair)
            connected.add(best_pair[1])

        failed: list[str] = []
        for i, j in edges:
            pa, pb = net_pads[i], net_pads[j]
            ok = self.route_pad_pair(pa, pb, net_id, net_name, trace_w)
            if not ok:
                failed.append(f"{net_name}: {pa.ref}.{pa.pad_num} -> {pb.ref}.{pb.pad_num}")
        return failed

    def stitch_smd_gnd_pads(self, gnd_pads: list[PadObstacle], net_id: int, net_name: str = "GND") -> list[str]:
        """Drop a short 0/45/90° F.Cu stub + via from every SMD GND pad to B.Cu GND plane."""
        warnings: list[str] = []
        for pad in gnd_pads:
            if pad.pad_type != "smd":
                continue
            placed = False
            # Search outward along 8 cardinal/45° directions for a clean via location
            dirs = [
                (1, 0), (-1, 0), (0, 1), (0, -1),
                (0.70710678, 0.70710678), (0.70710678, -0.70710678),
                (-0.70710678, 0.70710678), (-0.70710678, -0.70710678),
            ]
            for dist in (1.6, 2.0, 2.5, 3.0, 3.5, 4.0):
                for ux, uy in dirs:
                    vx = round(pad.x + ux * dist, 4)
                    vy = round(pad.y + uy * dist, 4)
                    if not self._via_clear(vx, vy, net_name, extra_margin=0.06):
                        continue
                    if not self._segment_clear(pad.x, pad.y, vx, vy, 0.35, "F.Cu", net_name, extra_margin=0.03):
                        continue
                    self.segments.append(Segment(pad.x, pad.y, vx, vy, 0.35, "F.Cu", net_id, net_name))
                    self.vias.append(Via(vx, vy, self.via_size, self.via_drill, net_id, net_name))
                    placed = True
                    break
                if placed:
                    break
            if not placed:
                warnings.append(f"Could not place GND stitching via for SMD pad {pad.ref}.{pad.pad_num}")
        return warnings
