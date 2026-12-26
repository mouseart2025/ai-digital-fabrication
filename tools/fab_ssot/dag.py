#!/usr/bin/env python3
"""Field-Level Content-Addressed SSOT Merkle DAG (PRD v0.4 · Gate C).

Pure Python 3.9+ stdlib (< 300 lines). Each engineering domain node declares the
exact JSON-Path input slices it consumes and its upstream node dependencies:
  - Editing `$.appearance.color` / `$.appearance.cmf` invalidates ONLY `concept_render`
    and `cockpit`; `l1_chassis`, `l2_islands`, `pinmap`, `wiring`, `pcb`, `firmware`,
    and `e3_record` stay cache-hit (recompute count == 0).
  - Editing `$.appearance.corner_radius_mm` invalidates `l3_shell`, `dfm_gate`, `cockpit`
    and automatically marks any prior `e3_record` as `stale`, while keeping `pcb`/`firmware`
    untouched.
  - Editing `$.instances` (e.g. button count 1 -> 3) cascades across `l2_islands`,
    `pinmap`, `wiring`, `pcb`, `firmware`, `cockpit`, and marks `e3_record` `stale`.
  - Rejects raw B-Rep face/edge indices (e.g. `face_42`, `edge_7`) in favor of Named
    Semantic Datums (`front_bezel.center`, `rear_wall.usbc_port`).
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

_MISSING = object()
_RAW_BREP_INDEX_RE = re.compile(
    r"^(?:face|edge|vertex|solid|shell|wire|topods_face|brep_face)[\s_\-#:\[]*\d+\]?$",
    re.IGNORECASE,
)


def extract_json_path(doc: dict[str, Any], path: str) -> Any:
    """Resolve a dot-separated JSON-Path (`$.a.b.c`) from a dict; returns None if absent."""
    if path == "$":
        return doc
    clean = path[2:] if path.startswith("$.") else path.lstrip("$")
    cur: Any = doc
    for seg in clean.split("."):
        if not seg:
            continue
        if isinstance(cur, dict) and seg in cur:
            cur = cur[seg]
        else:
            return None
    return cur


def _canonical_sha256(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class NodeSpec:
    name: str
    input_paths: tuple[str, ...]
    deps: tuple[str, ...] = ()
    affects_geometry: bool = False


DEFAULT_NODE_SPECS: tuple[NodeSpec, ...] = (
    NodeSpec("skeleton", ("$.skeleton", "$.instances"), (), affects_geometry=True),
    NodeSpec(
        "concept_render",
        ("$.appearance.color", "$.appearance.cmf", "$.appearance.style", "$.skeleton"),
        ("skeleton",),
    ),
    NodeSpec(
        "l1_chassis",
        ("$.skeleton", "$.interfaces", "$.manufacturing.printer_profile", "$.instances", "$.hardware_mode"),
        ("skeleton",),
        affects_geometry=True,
    ),
    NodeSpec(
        "l2_islands",
        ("$.interfaces", "$.instances", "$.datums", "$.manufacturing.printer_profile", "$.hardware_mode"),
        ("skeleton",),
        affects_geometry=True,
    ),
    NodeSpec(
        "l3_shell",
        ("$.skeleton", "$.appearance.corner_radius_mm", "$.appearance.organic_params", "$.hardware_mode"),
        ("skeleton",),
        affects_geometry=True,
    ),
    NodeSpec("dfm_gate", ("$.manufacturing.printer_profile",), ("l1_chassis", "l2_islands", "l3_shell")),
    NodeSpec("cots_gate", ("$.interfaces", "$.instances"), ("l1_chassis", "l2_islands", "l3_shell")),
    NodeSpec("pinmap", ("$.instances", "$.electronics.mcu", "$.electronics.bus_assignments", "$.bom_slots"), ()),
    NodeSpec("wiring", ("$.instances", "$.electronics", "$.hardware_mode"), ("pinmap",)),
    NodeSpec("pcb", ("$.instances", "$.electronics", "$.pcb", "$.hardware_mode"), ("pinmap", "wiring")),
    NodeSpec("firmware", ("$.instances", "$.electronics", "$.firmware", "$.bom_slots"), ("pinmap",)),
    NodeSpec(
        "cockpit",
        ("$.appearance.color", "$.appearance.cmf", "$.title", "$.hardware_mode", "$.bom_slots"),
        ("concept_render", "l1_chassis", "l2_islands", "l3_shell", "dfm_gate", "cots_gate", "wiring"),
    ),
)


@dataclass
class SSOTState:
    revision: str = ""
    geometry_digest: str = ""
    node_hashes: dict[str, str] = field(default_factory=dict)
    e3_verified_geometry_digest: str | None = None
    e3_status: str = "unverified"  # "unverified" | "valid" | "stale"
    recompute_counts: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SSOTState":
        return cls(
            revision=str(data.get("revision") or ""),
            geometry_digest=str(data.get("geometry_digest") or ""),
            node_hashes=dict(data.get("node_hashes") or {}),
            e3_verified_geometry_digest=data.get("e3_verified_geometry_digest"),
            e3_status=str(data.get("e3_status") or "unverified"),
            recompute_counts={str(k): int(v) for k, v in (data.get("recompute_counts") or {}).items()},
        )


@dataclass
class BuildPlan:
    revision: str
    geometry_digest: str
    node_hashes: dict[str, str]
    recompute_nodes: list[str]
    cache_hit_nodes: list[str]
    e3_status: str  # "unverified" | "valid" | "stale"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def validate_semantic_datums(
    declared_datums: dict[str, Any],
    feature_anchors: list[dict[str, Any]],
) -> list[str]:
    """Ensure all feature anchors bind to Named Semantic Datums, never raw B-Rep face indices."""
    errors: list[str] = []
    valid_names = set(declared_datums.keys())
    for idx, anchor in enumerate(feature_anchors):
        fid = str(anchor.get("id") or f"feature_{idx}")
        datum = str(anchor.get("datum") or "").strip()
        if not datum:
            errors.append(f"[DATUM-01] Feature '{fid}' is missing required named semantic `datum`.")
            continue
        if _RAW_BREP_INDEX_RE.match(datum):
            errors.append(
                f"[DATUM-02] Feature '{fid}' binds raw B-Rep topological index '{datum}'; "
                "must bind a Named Semantic Datum declared on the skeleton."
            )
            continue
        if valid_names and datum not in valid_names:
            errors.append(
                f"[DATUM-03] Feature '{fid}' references undeclared datum '{datum}' "
                f"(declared: {sorted(valid_names)})."
            )
    return errors


class SSOTDagEngine:
    """Content-addressed Merkle DAG planner and incremental executor."""

    def __init__(self, specs: tuple[NodeSpec, ...] = DEFAULT_NODE_SPECS) -> None:
        self._specs: dict[str, NodeSpec] = {s.name: s for s in specs}
        self._order: list[str] = self._topo_sort()

    def _topo_sort(self) -> list[str]:
        visited: set[str] = set()
        visiting: set[str] = set()
        order: list[str] = []

        def dfs(name: str) -> None:
            if name in visited:
                return
            if name in visiting:
                raise ValueError(f"Cycle detected in SSOT DAG at node '{name}'")
            visiting.add(name)
            for dep in self._specs[name].deps:
                if dep not in self._specs:
                    raise ValueError(f"Unknown upstream dependency '{dep}' on node '{name}'")
                dfs(dep)
            visiting.remove(name)
            visited.add(name)
            order.append(name)

        for n in self._specs:
            dfs(n)
        return order

    def compute_node_hashes(self, spec: dict[str, Any]) -> tuple[dict[str, str], str, str]:
        """Compute Merkle SHA-256 per node, root revision, and geometry-only digest."""
        hashes: dict[str, str] = {}
        for name in self._order:
            ns = self._specs[name]
            payload = {
                "node": name,
                "inputs": {p: extract_json_path(spec, p) for p in ns.input_paths},
                "deps": {d: hashes[d] for d in ns.deps},
            }
            hashes[name] = _canonical_sha256(payload)
        geo_nodes = {n: hashes[n] for n in self._order if self._specs[n].affects_geometry}
        geo_digest = _canonical_sha256(geo_nodes)
        revision = _canonical_sha256(hashes)[:12]
        return hashes, revision, geo_digest

    def plan_build(self, spec: dict[str, Any], prev_state: SSOTState | None = None) -> BuildPlan:
        """Determine exact recompute vs cache-hit nodes and E3 staleness."""
        prev = prev_state or SSOTState()
        hashes, revision, geo_digest = self.compute_node_hashes(spec)
        recompute: list[str] = []
        cache_hit: list[str] = []
        for name in self._order:
            if prev.node_hashes.get(name) == hashes[name]:
                cache_hit.append(name)
            else:
                recompute.append(name)

        if prev.e3_verified_geometry_digest is None:
            e3_status = "unverified"
        elif prev.e3_verified_geometry_digest == geo_digest:
            e3_status = "valid"
        else:
            e3_status = "stale"

        return BuildPlan(
            revision=revision,
            geometry_digest=geo_digest,
            node_hashes=hashes,
            recompute_nodes=recompute,
            cache_hit_nodes=cache_hit,
            e3_status=e3_status,
        )

    def execute_build(
        self,
        spec: dict[str, Any],
        executors: dict[str, Callable[[dict[str, Any]], Any]] | None = None,
        prev_state: SSOTState | None = None,
    ) -> tuple[SSOTState, BuildPlan, dict[str, Any]]:
        """Run executors ONLY for invalidated nodes and return updated SSOTState."""
        prev = prev_state or SSOTState()
        plan = self.plan_build(spec, prev)
        counts = dict(prev.recompute_counts)
        outputs: dict[str, Any] = {}
        exec_map = executors or {}
        for name in plan.recompute_nodes:
            counts[name] = counts.get(name, 0) + 1
            if name in exec_map:
                outputs[name] = exec_map[name](spec)

        new_state = SSOTState(
            revision=plan.revision,
            geometry_digest=plan.geometry_digest,
            node_hashes=plan.node_hashes,
            e3_verified_geometry_digest=prev.e3_verified_geometry_digest,
            e3_status=plan.e3_status,
            recompute_counts=counts,
        )
        return new_state, plan, outputs

    @staticmethod
    def record_e3_verified(state: SSOTState) -> SSOTState:
        """Bind physical E3 verification to the current geometry_digest."""
        return SSOTState(
            revision=state.revision,
            geometry_digest=state.geometry_digest,
            node_hashes=dict(state.node_hashes),
            e3_verified_geometry_digest=state.geometry_digest,
            e3_status="valid",
            recompute_counts=dict(state.recompute_counts),
        )
