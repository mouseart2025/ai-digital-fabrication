#!/usr/bin/env python3
"""Zero-dependency binary STL watertightness & bounding-box gate (ARCH v0.3).

Can be imported by project generators or run standalone on any directory of STLs:
    python3 tools/fab_gates/stl_gate.py projects/01-fab-genome/design/exports
"""

from __future__ import annotations

import json
import struct
import sys
from collections import Counter
from pathlib import Path
from typing import Any


def _qpt(pt: tuple[float, float, float], ndigits: int = 4) -> tuple[int, int, int]:
    s = 10 ** ndigits
    return (round(pt[0] * s), round(pt[1] * s), round(pt[2] * s))


def parse_binary_stl(stl_path: Path) -> dict[str, Any]:
    """Parse a binary STL and compute exact triangle count, AABB, and open boundary edges."""
    data = stl_path.read_bytes()
    if len(data) < 84:
        raise ValueError(f"{stl_path.name}: file too small ({len(data)} bytes) to be a valid binary STL")

    tri_count = struct.unpack_from("<I", data, 80)[0]
    expected_len = 84 + tri_count * 50
    if len(data) != expected_len:
        raise ValueError(f"{stl_path.name}: size {len(data)} != expected {expected_len} for {tri_count} triangles")

    min_x = min_y = min_z = float("inf")
    max_x = max_y = max_z = float("-inf")
    edge_counts: Counter[tuple[tuple[int, int, int], tuple[int, int, int]]] = Counter()

    offset = 84
    for _ in range(tri_count):
        vals = struct.unpack_from("<12fH", data, offset)
        offset += 50
        v0 = (vals[3], vals[4], vals[5])
        v1 = (vals[6], vals[7], vals[8])
        v2 = (vals[9], vals[10], vals[11])
        for vx, vy, vz in (v0, v1, v2):
            if vx < min_x: min_x = vx
            if vy < min_y: min_y = vy
            if vz < min_z: min_z = vz
            if vx > max_x: max_x = vx
            if vy > max_y: max_y = vy
            if vz > max_z: max_z = vz

        q0, q1, q2 = _qpt(v0), _qpt(v1), _qpt(v2)
        for a, b in ((q0, q1), (q1, q2), (q2, q0)):
            key = (a, b) if a <= b else (b, a)
            edge_counts[key] += 1

    open_edges = sum(1 for c in edge_counts.values() if c == 1)
    non_manifold_edges = sum(1 for c in edge_counts.values() if c > 2)
    return {
        "file": stl_path.name,
        "triangles": tri_count,
        "open_edges": open_edges,
        "non_manifold_edges": non_manifold_edges,
        "watertight": open_edges == 0,
        "bbox_min_mm": [round(min_x, 2), round(min_y, 2), round(min_z, 2)],
        "bbox_max_mm": [round(max_x, 2), round(max_y, 2), round(max_z, 2)],
        "size_mm": [round(max_x - min_x, 2), round(max_y - min_y, 2), round(max_z - min_z, 2)],
    }


def check_stl_watertight(stl_paths: list[Path]) -> dict[str, Any]:
    """Run watertightness check across a list of STL files and return a code_grade-compatible dict."""
    results = []
    total_open = 0
    for p in sorted(stl_paths):
        info = parse_binary_stl(p)
        total_open += info["open_edges"]
        results.append(info)
    status = "PASS" if (results and total_open == 0) else ("EMPTY" if not results else "FAIL")
    return {
        "status": status,
        "stl_count": len(results),
        "open_edges": total_open,
        "files": results,
    }


def check_bbox_overlap(info_a: dict[str, Any], info_b: dict[str, Any], tol_mm: float = 0.05) -> dict[str, Any]:
    """Compute signed axis-aligned bounding-box overlap between two parsed STL dicts."""
    a0, a1 = info_a["bbox_min_mm"], info_a["bbox_max_mm"]
    b0, b1 = info_b["bbox_min_mm"], info_b["bbox_max_mm"]
    overlaps = [min(a1[i], b1[i]) - max(a0[i], b0[i]) for i in range(3)]
    is_overlap = all(ov > tol_mm for ov in overlaps)
    return {
        "pair": f"{info_a['file']} <-> {info_b['file']}",
        "overlap_mm": [round(x, 3) for x in overlaps],
        "collides": is_overlap,
    }


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python3 tools/fab_gates/stl_gate.py <stl_dir_or_file> [...]", file=sys.stderr)
        return 2
    stls: list[Path] = []
    for arg in sys.argv[1:]:
        p = Path(arg)
        if p.is_dir():
            stls.extend(sorted(p.glob("*.stl")))
        elif p.is_file():
            stls.append(p)
    report = check_stl_watertight(stls)
    print(json.dumps({"status": report["status"], "stl_count": report["stl_count"], "open_edges": report["open_edges"]}, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
