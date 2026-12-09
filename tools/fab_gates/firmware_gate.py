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

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def _find_toolchains() -> dict[str, str | None]:
    return {
        "pio": shutil.which("pio") or shutil.which("platformio"),
        "arduino_cli": shutil.which("arduino-cli"),
        "cxx": shutil.which("clang++") or shutil.which("g++") or shutil.which("c++"),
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

    ino_files = sorted(fw_dir.rglob("*.ino"))
    cpp_files = sorted(fw_dir.rglob("*.cpp"))
    h_files = sorted(fw_dir.rglob("*.h")) + sorted(fw_dir.rglob("*.hpp"))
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
    compile_log = ""

    if pio_ini.exists() and toolchains["pio"]:
        compiler_used = "platformio"
        res = subprocess.run([toolchains["pio"], "run", "-d", str(fw_dir)], capture_output=True, text=True)
        compile_status = "PASS" if res.returncode == 0 else "FAIL"
        compile_log = (res.stdout + "\n" + res.stderr).strip()[-600:]
    elif ino_files and toolchains["arduino_cli"]:
        compiler_used = "arduino-cli"
        sketch_dir = ino_files[0].parent
        res = subprocess.run(
            [toolchains["arduino_cli"], "compile", "--fqbn", fqbn, str(sketch_dir)],
            capture_output=True,
            text=True,
        )
        compile_status = "PASS" if res.returncode == 0 else "FAIL"
        compile_log = (res.stdout + "\n" + res.stderr).strip()[-600:]

    if compile_status == "FAIL" or sil_res["status"] in ("FAIL", "COMPILE_FAIL", "TIMEOUT"):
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
        "compile_status": compile_status,
        "compile_log_tail": compile_log,
        "install_hint": "Install `brew install arduino-cli` (and `arduino-cli core install esp32:esp32`) or `pip install platformio` to enable real MCU compilation.",
    }


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python3 tools/fab_gates/firmware_gate.py <workspace_dir>", file=sys.stderr)
        return 2
    res = run_firmware_gate(Path(sys.argv[1]))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["status"] in ("PASS", "PASS_SIL_HOST", "SKIPPED_NO_TOOLCHAIN") else 1


if __name__ == "__main__":
    sys.exit(main())
