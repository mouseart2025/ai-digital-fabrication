#!/usr/bin/env python3
"""Firmware Compile, SIL Host Unit-Test & Static Sanity Gate (ARCH v0.6).

Audits `firmware/` inside a project or shadow-eval workspace:
1. Detects `.ino`, `platformio.ini`, and `src/*.cpp`/`*.h` source files.
2. Runs lightweight static sanity checks (entry points, non-empty implementation).
3. Executes real C++ host Software-in-the-Loop (SIL) unit tests (`*test*.cpp`)
   using the system C++ compiler (`clang++` / `g++` / `c++`) and captures pass/fail.
4. If `pio`/`platformio` or `arduino-cli` is available locally, executes real MCU
   compilation; otherwise degrades gracefully to `SKIPPED_NO_TOOLCHAIN` for MCU
   while still grading real SIL host test execution.

Usage:
    python3 tools/fab_gates/firmware_gate.py <workspace_dir>
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def _find_executable(names: tuple[str, ...], fallback_paths: tuple[Path, ...]) -> str | None:
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    for cand in fallback_paths:
        if cand.is_file() and os.access(cand, os.X_OK):
            return str(cand)
    return None


def _find_toolchains() -> dict[str, str | None]:
    home = Path.home()
    return {
        "pio": _find_executable(
            ("pio", "platformio"),
            (
                home / ".platformio" / "penv" / "bin" / "pio",
                home / ".platformio" / "penv" / "bin" / "platformio",
                Path("/opt/homebrew/bin/pio"),
                Path("/usr/local/bin/pio"),
                home / ".local" / "bin" / "pio",
            ),
        ),
        "arduino_cli": _find_executable(
            ("arduino-cli",),
            (
                Path("/opt/homebrew/bin/arduino-cli"),
                Path("/usr/local/bin/arduino-cli"),
                home / ".local" / "bin" / "arduino-cli",
            ),
        ),
        "cxx": shutil.which("clang++") or shutil.which("g++") or shutil.which("c++"),
    }


def _check_pio_artifact_freshness(fw_dir: Path, watched_files: list[Path]) -> dict[str, Any]:
    """Verify `.pio/build/*/firmware.bin` (or .elf/.hex) exists, is non-empty, and is not older than sources."""
    build_root = fw_dir / ".pio" / "build"
    if not build_root.is_dir():
        return {"found": False, "is_fresh": False, "path": None, "size_bytes": 0}
    candidates: list[Path] = []
    for ext in ("firmware.bin", "firmware.hex", "firmware.elf"):
        candidates.extend(sorted(build_root.glob(f"*/{ext}")))
    if not candidates:
        return {"found": False, "is_fresh": False, "path": None, "size_bytes": 0}
    newest = max(candidates, key=lambda p: p.stat().st_mtime)
    size_bytes = newest.stat().st_size
    latest_src_mtime = max((p.stat().st_mtime for p in watched_files if p.exists()), default=0.0)
    is_fresh = size_bytes > 0 and (newest.stat().st_mtime + 2.0 >= latest_src_mtime)
    return {
        "found": True,
        "is_fresh": is_fresh,
        "path": str(newest.relative_to(fw_dir)),
        "size_bytes": size_bytes,
    }


def _run_host_sil_tests(fw_dir: Path, cpp_files: list[Path], cxx: str | None) -> dict[str, Any]:
    """Compile and execute C++ host unit tests (*test*.cpp with int main) using local C++ compiler."""
    test_files = [
        p for p in cpp_files
        if "test" in p.name.lower() and re.search(r"\bint\s+main\s*\(", p.read_text(encoding="utf-8", errors="ignore"))
    ]
    if not test_files:
        return {"status": "NO_HOST_TESTS", "test_file": None, "output_tail": ""}
    if not cxx:
        return {"status": "SKIPPED_NO_CXX", "test_file": test_files[0].name, "output_tail": ""}

    tf = test_files[0]
    tf_text = tf.read_text(encoding="utf-8", errors="ignore")
    included_cpp_names = {
        Path(m).name for m in re.findall(r'#include\s*["<]([^">]+\.cpp)[">]', tf_text)
    }
    inc_dirs: list[Path] = [fw_dir, tf.parent]
    for sub in ("src", "include", "test"):
        d = fw_dir / sub
        if d.is_dir():
            inc_dirs.append(d)
    lib_root = fw_dir / "lib"
    lib_cpps: list[Path] = []
    if lib_root.is_dir():
        for d in sorted(lib_root.rglob("*")):
            if d.is_dir() and d.name in ("src", "include"):
                inc_dirs.append(d)
            elif d.is_file() and d.suffix == ".cpp" and d.name not in included_cpp_names:
                txt = d.read_text(encoding="utf-8", errors="ignore")
                if not re.search(r"#include\s*<Arduino\.h>", txt):
                    lib_cpps.append(d)

    # Deduplicate include dirs while preserving order
    seen: set[Path] = set()
    inc_flags: list[str] = []
    for d in inc_dirs:
        rd = d.resolve()
        if rd not in seen:
            seen.add(rd)
            inc_flags.extend(["-I", str(rd)])

    with tempfile.TemporaryDirectory() as td:
        bin_path = Path(td) / "host_test_runner"
        cmd = [cxx, "-std=c++17", "-Wall", *inc_flags, str(tf), *[str(p) for p in lib_cpps], "-o", str(bin_path)]
        comp = subprocess.run(cmd, capture_output=True, text=True)
        if comp.returncode != 0:
            return {
                "status": "COMPILE_FAIL",
                "test_file": str(tf.relative_to(fw_dir)),
                "output_tail": (comp.stdout + "\n" + comp.stderr).strip()[-500:],
            }
        try:
            run = subprocess.run([str(bin_path)], capture_output=True, text=True, timeout=10)
            out = (run.stdout + "\n" + run.stderr).strip()[-500:]
            return {
                "status": "PASS" if run.returncode == 0 else "FAIL",
                "test_file": str(tf.relative_to(fw_dir)),
                "output_tail": out,
            }
        except subprocess.TimeoutExpired:
            return {"status": "TIMEOUT", "test_file": str(tf.relative_to(fw_dir)), "output_tail": "Test timed out (>10s)"}


def run_firmware_gate(workspace_dir: Path, fqbn: str = "esp32:esp32:XIAO_ESP32S3") -> dict[str, Any]:
    """Audit firmware sources, run real C++ SIL host tests, and run MCU compilation when installed."""
    ws = workspace_dir.resolve()
    fw_dir = ws / "firmware"
    if not fw_dir.exists():
        return {"status": "EMPTY", "source_files": [], "error": "Missing firmware/ directory"}

    def _not_pio_internal(p: Path) -> bool:
        return ".pio" not in p.relative_to(fw_dir).parts

    ino_files = [p for p in sorted(fw_dir.rglob("*.ino")) if _not_pio_internal(p)]
    cpp_files = [p for p in sorted(fw_dir.rglob("*.cpp")) if _not_pio_internal(p)]
    h_files = [p for p in sorted(fw_dir.rglob("*.h")) + sorted(fw_dir.rglob("*.hpp")) if _not_pio_internal(p)]
    pio_ini = fw_dir / "platformio.ini"
    all_src = ino_files + cpp_files + h_files

    if not all_src:
        return {"status": "EMPTY", "source_files": [], "error": "No C/C++/Arduino source files in firmware/"}

    joined = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in all_src)
    has_arduino_entry = bool(re.search(r"\bvoid\s+setup\s*\(", joined) and re.search(r"\bvoid\s+loop\s*\(", joined))
    has_cpp_main = bool(re.search(r"\bint\s+main\s*\(", joined))
    has_host_tests = any("test" in p.name.lower() for p in cpp_files)

    static_ok = (has_arduino_entry or has_cpp_main) and len(joined.strip()) > 200
    toolchains = _find_toolchains()

    # 1. Real SIL host C++ test compilation & execution
    sil_res = _run_host_sil_tests(fw_dir, cpp_files, toolchains["cxx"])

    # 2. Real MCU compilation if PlatformIO / arduino-cli is installed
    compile_status = "SKIPPED_NO_TOOLCHAIN"
    compiler_used = None
    compiler_path = None
    compile_log = ""
    artifact_info: dict[str, Any] | None = None

    if pio_ini.exists() and toolchains["pio"]:
        compiler_used = "platformio"
        compiler_path = toolchains["pio"]
        res = subprocess.run([toolchains["pio"], "run", "-d", str(fw_dir)], capture_output=True, text=True)
        compile_log = (res.stdout + "\n" + res.stderr).strip()[-600:]
        if res.returncode == 0:
            artifact_info = _check_pio_artifact_freshness(fw_dir, all_src + [pio_ini])
            compile_status = "PASS" if artifact_info["is_fresh"] else "FAIL_STALE_ARTIFACT"
        else:
            compile_status = "FAIL"
    elif ino_files and toolchains["arduino_cli"]:
        compiler_used = "arduino-cli"
        compiler_path = toolchains["arduino_cli"]
        sketch_dir = ino_files[0].parent
        res = subprocess.run(
            [toolchains["arduino_cli"], "compile", "--fqbn", fqbn, str(sketch_dir)],
            capture_output=True,
            text=True,
        )
        compile_status = "PASS" if res.returncode == 0 else "FAIL"
        compile_log = (res.stdout + "\n" + res.stderr).strip()[-600:]

    if compile_status in ("FAIL", "FAIL_STALE_ARTIFACT") or sil_res["status"] in ("FAIL", "COMPILE_FAIL", "TIMEOUT"):
        overall = "FAIL"
    elif compile_status == "PASS":
        overall = "PASS"
    elif sil_res["status"] == "PASS" and static_ok:
        overall = "PASS_SIL_HOST"
    else:
        overall = "SKIPPED_NO_TOOLCHAIN" if static_ok else "FAIL_STATIC"

    return {
        "status": overall,
        "static_sanity_ok": static_ok,
        "has_arduino_entry": has_arduino_entry,
        "has_cpp_main": has_cpp_main,
        "has_host_tests": has_host_tests,
        "has_platformio_ini": pio_ini.exists(),
        "host_sil_tests": sil_res,
        "source_count": len(all_src),
        "source_files": [str(p.relative_to(ws)) for p in all_src[:12]],
        "compiler_used": compiler_used,
        "compiler_path": compiler_path,
        "compile_status": compile_status,
        "firmware_artifact": artifact_info,
        "compile_log_tail": compile_log,
        "install_hint": "Install `brew install arduino-cli` (and `arduino-cli core install esp32:esp32`) or `pip install platformio` to enable real MCU compilation.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Firmware Compile, SIL Host Unit-Test & Static Sanity Gate")
    parser.add_argument("workspace_dir", help="Project workspace directory containing firmware/")
    parser.add_argument("--fqbn", default="esp32:esp32:XIAO_ESP32S3", help="Arduino CLI FQBN (when compiling .ino)")
    parser.add_argument(
        "--require-compile",
        action="store_true",
        help="Require real MCU compilation (exit 1 on PASS_SIL_HOST or SKIPPED_NO_TOOLCHAIN)",
    )
    parser.add_argument(
        "--allow-no-toolchain",
        action="store_true",
        help="Allow SKIPPED_NO_TOOLCHAIN without SIL tests to exit 0 (not recommended for release)",
    )
    args = parser.parse_args()

    res = run_firmware_gate(Path(args.workspace_dir), fqbn=args.fqbn)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    status = res["status"]
    if args.require_compile:
        return 0 if status == "PASS" else 1
    if status in ("PASS", "PASS_SIL_HOST"):
        return 0
    if status == "SKIPPED_NO_TOOLCHAIN" and args.allow_no_toolchain:
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
