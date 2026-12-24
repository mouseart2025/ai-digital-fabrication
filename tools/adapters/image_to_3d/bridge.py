#!/usr/bin/env python3
"""Zero-Dependency Subprocess Bridge for Image-to-3D Organic Shell CLIs.

Implements an optional FabLab-Full executable adapter under `tools/adapters/image_to_3d/`:
  - Strict subprocess/BYOK isolation (Hunyuan3D / Tripo / Meshy / TripoSR CLIs)
  - Auto-probes `IMAGE_TO_3D_CLI`, `hunyuan3d-cli`, `tripo-cli`, `meshy-cli`
  - Pure-Python binary/ASCII STL mesh hygiene inspection (triangle count, bbox,
    unit-cube normalization detection & recommended scale factor for `organic_shell.py`)
  - Read-only default guard: writing raw mesh to workspace requires `allow_write=True`
  - JSONL audit trail for every subprocess invocation
  - Honest graceful fallback to `tools/fab_cad/organic_shell.py` pure-NumPy SDF

Usage:
    python3 tools/adapters/image_to_3d/bridge.py --probe --json
    python3 tools/adapters/image_to_3d/bridge.py --image concept.png --out-mesh raw.stl --target-height-mm 120 --allow-write --json
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import shutil
import struct
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

FALLBACK_TOOL = "tools/fab_cad/organic_shell.py"


@dataclass
class ImageTo3DProbe:
    available: bool
    binary: str | None = None
    backend: str = "unavailable"
    byok_env_present: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    fallback_to: str = FALLBACK_TOOL
    install_hint: str = ""


@dataclass
class MeshHygiene:
    format: str  # "stl_binary" | "stl_ascii" | "other"
    triangles: int
    bbox_min: list[float]
    bbox_max: list[float]
    size_xyz: list[float]
    looks_unit_cube: bool
    recommended_scale_to_target: float | None = None


@dataclass
class ImageTo3DResult:
    ok: bool
    source: str  # "image_to_3d_cli" | "fallback_organic_shell_sdf" | "error"
    image_path: str
    mesh_path: str | None
    exit_code: int
    duration_ms: int
    mesh_hygiene: MeshHygiene | None = None
    fallback_used: bool = False
    fallback_to: str = FALLBACK_TOOL
    warnings: list[str] = field(default_factory=list)
    error: str | None = None


RESTRICTED_BACKEND_WARNINGS: tuple[tuple[str, str], ...] = (
    (
        "hunyuan",
        "LICENSE_NOTICE: Hunyuan3D 2.1 uses Tencent Community License (territorial exclusions: EU/UK/South Korea; MAU cap). Prefer MIT-licensed TRELLIS.2 (`trellis2-cli`) for global commercial deployments.",
    ),
    (
        "partfield",
        "LICENSE_NOTICE: PartField is licensed under NVIDIA Non-Commercial License and must not be enabled as a commercial default.",
    ),
    (
        "rmbg",
        "LICENSE_NOTICE: briaai/RMBG-1.4 is CC-BY-NC-4.0 (non-commercial); replace foreground segmentation weights before commercial use.",
    ),
)


def check_backend_license_warnings(backend_name: str) -> list[str]:
    """Return compliance warnings if an Image-to-3D backend uses restricted/non-commercial weights."""
    low = (backend_name or "").lower()
    return [msg for token, msg in RESTRICTED_BACKEND_WARNINGS if token in low]


def probe_image_to_3d_cli(manifest_path: Path | None = None) -> ImageTo3DProbe:
    """Strictly read-only probe for local Image-to-3D CLI or BYOK env keys."""
    mpath = manifest_path or (_THIS_DIR / "adapter.json")
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    hints = manifest.get("install_hints") or {}
    hint = str(hints.get("macos") or hints.get("linux") or "")

    byok_keys = [k for k in ("TRELLIS2_ENDPOINT", "TRIPO_API_KEY", "MESHY_API_KEY", "HUNYUAN3D_ENDPOINT") if os.environ.get(k)]
    lic_warnings: list[str] = []
    if "HUNYUAN3D_ENDPOINT" in byok_keys:
        lic_warnings.append(
            "LICENSE_NOTICE: HUNYUAN3D_ENDPOINT detected — Hunyuan3D 2.1 uses Tencent Community License "
            "(excludes EU/UK/South Korea, MAU cap). Prefer MIT-licensed TRELLIS.2 for unrestricted commercial use."
        )

    cli_env = os.environ.get("IMAGE_TO_3D_CLI")
    if cli_env and os.path.isfile(cli_env) and os.access(cli_env, os.X_OK):
        bname = Path(cli_env).name
        lic_warnings.extend(check_backend_license_warnings(bname))
        return ImageTo3DProbe(
            available=True,
            binary=cli_env,
            backend=bname,
            byok_env_present=byok_keys,
            warnings=lic_warnings,
            fallback_to=str(manifest.get("fallback_to", FALLBACK_TOOL)),
        )

    for bname in ("trellis2-cli", "tripo-cli", "meshy-cli", "hunyuan3d-cli"):
        hit = shutil.which(bname)
        if hit:
            lic_warnings.extend(check_backend_license_warnings(bname))
            return ImageTo3DProbe(
                available=True,
                binary=hit,
                backend=bname,
                byok_env_present=byok_keys,
                warnings=lic_warnings,
                fallback_to=str(manifest.get("fallback_to", FALLBACK_TOOL)),
            )

    return ImageTo3DProbe(
        available=False,
        byok_env_present=byok_keys,
        warnings=[
            f"No Image-to-3D CLI found on PATH or IMAGE_TO_3D_CLI. Falling back to {manifest.get('fallback_to', FALLBACK_TOOL)}."
        ],
        fallback_to=str(manifest.get("fallback_to", FALLBACK_TOOL)),
        install_hint=hint,
    )


def inspect_stl_mesh(stl_path: Path, target_height_mm: float | None = None) -> MeshHygiene:
    """Pure-Python binary/ASCII STL triangle count, bounding box, and unit-cube check."""
    data = stl_path.read_bytes()
    min_x = min_y = min_z = float("inf")
    max_x = max_y = max_z = float("-inf")
    tri_count = 0
    fmt = "other"

    def _upd(x: float, y: float, z: float) -> None:
        nonlocal min_x, min_y, min_z, max_x, max_y, max_z
        if x < min_x:
            min_x = x
        if y < min_y:
            min_y = y
        if z < min_z:
            min_z = z
        if x > max_x:
            max_x = x
        if y > max_y:
            max_y = y
        if z > max_z:
            max_z = z

    if len(data) >= 84:
        n_bin = struct.unpack("<I", data[80:84])[0]
        if 84 + n_bin * 50 == len(data) and n_bin > 0:
            fmt = "stl_binary"
            tri_count = n_bin
            off = 84
            for _ in range(n_bin):
                # Skip normal (12 bytes), read 3 vertices (36 bytes), skip attr (2 bytes)
                vals = struct.unpack("<9f", data[off + 12 : off + 48])
                _upd(vals[0], vals[1], vals[2])
                _upd(vals[3], vals[4], vals[5])
                _upd(vals[6], vals[7], vals[8])
                off += 50

    if fmt == "other":
        txt = data.decode("utf-8", errors="ignore")
        if "vertex" in txt:
            fmt = "stl_ascii"
            v_count = 0
            for ln in txt.splitlines():
                s = ln.strip()
                if s.startswith("vertex "):
                    parts = s.split()
                    if len(parts) >= 4:
                        try:
                            _upd(float(parts[1]), float(parts[2]), float(parts[3]))
                            v_count += 1
                        except ValueError:
                            continue
            tri_count = v_count // 3

    if tri_count == 0 or min_x == float("inf"):
        return MeshHygiene(
            format=fmt,
            triangles=0,
            bbox_min=[0.0, 0.0, 0.0],
            bbox_max=[0.0, 0.0, 0.0],
            size_xyz=[0.0, 0.0, 0.0],
            looks_unit_cube=False,
        )

    sx = round(max_x - min_x, 4)
    sy = round(max_y - min_y, 4)
    sz = round(max_z - min_z, 4)
    max_dim = max(sx, sy, sz)
    looks_unit = max_dim <= 5.0
    rec_scale = round(target_height_mm / sz, 4) if (target_height_mm and sz > 1e-6) else None

    return MeshHygiene(
        format=fmt,
        triangles=tri_count,
        bbox_min=[round(min_x, 4), round(min_y, 4), round(min_z, 4)],
        bbox_max=[round(max_x, 4), round(max_y, 4), round(max_z, 4)],
        size_xyz=[sx, sy, sz],
        looks_unit_cube=looks_unit,
        recommended_scale_to_target=rec_scale,
    )


class ImageTo3DBridge:
    """Subprocess bridge for external Image-to-3D CLIs with STL hygiene handoff."""

    def __init__(
        self,
        binary: str | None = None,
        audit_log_path: Path | None = None,
        runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
        read_only_default: bool = True,
    ) -> None:
        self.binary = binary
        self.audit_log_path = audit_log_path
        self._runner = runner or subprocess.run
        self.read_only_default = read_only_default

    def _audit(self, record: dict[str, Any]) -> None:
        if not self.audit_log_path:
            return
        self.audit_log_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"ts": _dt.datetime.now(_dt.timezone.utc).isoformat(), **record}
        with self.audit_log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def generate_mesh(
        self,
        image_path: Path | str,
        out_mesh_path: Path | str,
        *,
        target_height_mm: float | None = 120.0,
        allow_write: bool = False,
        allow_fallback: bool = True,
        timeout: int = 180,
    ) -> ImageTo3DResult:
        img = Path(image_path).resolve()
        out_mesh = Path(out_mesh_path).resolve()
        if not img.is_file():
            return ImageTo3DResult(
                ok=False,
                source="error",
                image_path=str(img),
                mesh_path=None,
                exit_code=2,
                duration_ms=0,
                error=f"Input concept image not found: {img}",
            )

        if self.read_only_default and not allow_write:
            self._audit({"action": "image_to_3d.blocked_write", "image": str(img), "target": str(out_mesh), "ok": False})
            return ImageTo3DResult(
                ok=False,
                source="error",
                image_path=str(img),
                mesh_path=None,
                exit_code=2,
                duration_ms=0,
                error="Blocked by read_only_default policy: writing output mesh requires allow_write=True.",
            )

        binary = self.binary
        if not binary:
            p = probe_image_to_3d_cli()
            if p.available and p.binary:
                binary = p.binary

        if not binary:
            if allow_fallback:
                return ImageTo3DResult(
                    ok=True,
                    source="fallback_organic_shell_sdf",
                    image_path=str(img),
                    mesh_path=None,
                    exit_code=0,
                    duration_ms=0,
                    fallback_used=True,
                    warnings=[
                        "No Image-to-3D CLI installed; fall back to pure-NumPy SDF organic shell in tools/fab_cad/organic_shell.py."
                    ],
                )
            return ImageTo3DResult(
                ok=False,
                source="error",
                image_path=str(img),
                mesh_path=None,
                exit_code=127,
                duration_ms=0,
                fallback_used=True,
                error=f"Image-to-3D CLI unavailable. Fallback: {FALLBACK_TOOL}",
            )

        out_mesh.parent.mkdir(parents=True, exist_ok=True)
        cmd = [binary, "--input", str(img), "--output", str(out_mesh)]
        t0 = time.monotonic()
        try:
            proc = self._runner(cmd, capture_output=True, text=True, timeout=timeout)
            dur_ms = int((time.monotonic() - t0) * 1000)
            ok = (proc.returncode == 0) and out_mesh.is_file()
            hygiene: MeshHygiene | None = None
            warnings: list[str] = check_backend_license_warnings(Path(binary).name)
            if ok and out_mesh.suffix.lower() == ".stl":
                hygiene = inspect_stl_mesh(out_mesh, target_height_mm=target_height_mm)
                if hygiene.looks_unit_cube:
                    warnings.append(
                        f"Mesh appears unit-cube normalized (size={hygiene.size_xyz}); "
                        f"pipe into tools/fab_cad/organic_shell.py with scale={hygiene.recommended_scale_to_target}."
                    )
            self._audit({
                "action": "image_to_3d.generate_mesh",
                "cmd": cmd,
                "ok": ok,
                "exit_code": proc.returncode,
                "duration_ms": dur_ms,
                "triangles": hygiene.triangles if hygiene else None,
            })
            return ImageTo3DResult(
                ok=ok,
                source="image_to_3d_cli",
                image_path=str(img),
                mesh_path=str(out_mesh) if out_mesh.is_file() else None,
                exit_code=proc.returncode,
                duration_ms=dur_ms,
                mesh_hygiene=hygiene,
                warnings=warnings,
                error=(None if ok else (proc.stderr.strip() or proc.stdout.strip() or "Image-to-3D CLI did not emit mesh")),
            )
        except subprocess.TimeoutExpired:
            dur_ms = int((time.monotonic() - t0) * 1000)
            self._audit({"action": "image_to_3d.generate_mesh", "cmd": cmd, "ok": False, "exit_code": 124, "timed_out": True})
            return ImageTo3DResult(
                ok=False,
                source="image_to_3d_cli",
                image_path=str(img),
                mesh_path=None,
                exit_code=124,
                duration_ms=dur_ms,
                error=f"Image-to-3D CLI timed out after {timeout}s.",
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Image-to-3D Organic Shell Subprocess Bridge")
    parser.add_argument("--probe", action="store_true", help="Probe local Image-to-3D CLI")
    parser.add_argument("--image", default=None, help="Input concept image path")
    parser.add_argument("--out-mesh", default=None, help="Output raw mesh path (.stl / .obj)")
    parser.add_argument("--target-height-mm", type=float, default=120.0, help="Target shell height in mm for scale hint")
    parser.add_argument("--allow-write", action="store_true", help="Explicitly allow writing --out-mesh")
    parser.add_argument("--no-fallback", action="store_true", help="Fail instead of graceful fallback if unavailable")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    probe = probe_image_to_3d_cli()
    payload: dict[str, Any] = {"probe": asdict(probe)}
    exit_code = 0

    if args.image:
        out_mesh = args.out_mesh or str(Path(args.image).with_suffix(".stl"))
        bridge = ImageTo3DBridge(binary=probe.binary if probe.available else None)
        res = bridge.generate_mesh(
            args.image,
            out_mesh,
            target_height_mm=args.target_height_mm,
            allow_write=args.allow_write,
            allow_fallback=not args.no_fallback,
        )
        payload["generation"] = asdict(res)
        exit_code = 0 if res.ok else 1

    if args.json or not (args.probe or args.image):
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        status = f"AVAILABLE ({probe.backend})" if probe.available else "UNAVAILABLE (FALLBACK)"
        print(f"Image-to-3D CLI: {status}")
        for w in probe.warnings:
            print(f"  Note: {w}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
