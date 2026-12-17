#!/usr/bin/env python3
"""Portable project emulator controller (strictly isolated to work/emulator/, volume=0)."""

import argparse
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gdb_client import DEFAULT_PORT, GDBClient
from game_addrs import FN_ELS_LOAD_AND_START, FN_GET_GLYPH_WIDTH, FN_TEXT_PRINTER_LOOP

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EMU_ROOT = os.path.join(PROJECT_ROOT, "work", "emulator")


def find_project_emulator():
    """Find portable PCSX-Redux or DuckStation executable strictly inside work/emulator/."""
    candidates = [
        os.path.join(EMU_ROOT, "pcsx-redux", "pcsx-redux.exe"),
        os.path.join(EMU_ROOT, "duckstation", "duckstation-qt-x64-ReleaseLTCG.exe"),
        os.path.join(EMU_ROOT, "duckstation", "duckstation-nogui-x64-ReleaseLTCG.exe"),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return os.path.abspath(p)
    return None


def stop_project_emulator(emu_path: str):
    """Stop ONLY processes matching the exact full path inside work/emulator/."""
    if not emu_path:
        return
    norm = emu_path.replace("'", "''")
    ps = (
        f"Get-CimInstance Win32_Process | "
        f"Where-Object {{ $_.ExecutablePath -eq '{norm}' }} | "
        f"ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force }}"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False)
    time.sleep(0.5)


def start_emulator(iso_path: str, port: int = DEFAULT_PORT):
    emu = find_project_emulator()
    if not emu:
        print(
            "No portable emulator found under work/emulator/.\n"
            "Place portable PCSX-Redux in work/emulator/pcsx-redux/pcsx-redux.exe\n"
            "(see docs/debug_tools.md for setup details)."
        )
        return 1

    stop_project_emulator(emu)

    args = [emu]
    if "pcsx-redux" in emu.lower():
        # PCSX-Redux CLI: load ISO, mute audio (volume=0), enable GDB server on custom port
        args += [
            "-iso", os.path.abspath(iso_path),
            "-no-audio",
            "-gdb",
            "-gdb-port", str(port),
            "-run",
        ]
    else:
        args += ["-batch", "-fastboot", os.path.abspath(iso_path)]

    subprocess.Popen(args, cwd=os.path.dirname(emu))
    print(f"Started {os.path.basename(emu)} (muted, GDB port {port}) with {iso_path}")
    return 0


def reset_debugger(port: int = DEFAULT_PORT):
    """Clear known breakpoints and resume the CPU if a previous run was interrupted."""
    with GDBClient(port=port) as gdb:
        for bp in (FN_ELS_LOAD_AND_START, FN_GET_GLYPH_WIDTH, FN_TEXT_PRINTER_LOOP):
            gdb.clear_bp(bp)
    print(f"Cleared known breakpoints and resumed CPU on GDB port {port}.")


def main():
    ap = argparse.ArgumentParser(description="Control project-local PS1 emulator")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_start = sub.add_parser("start")
    p_start.add_argument("iso", help="Path to .cue or .bin")
    p_start.add_argument("--port", type=int, default=DEFAULT_PORT)
    sub.add_parser("stop")
    p_rst = sub.add_parser("reset")
    p_rst.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = ap.parse_args()

    if args.cmd == "start":
        sys.exit(start_emulator(args.iso, args.port))
    elif args.cmd == "stop":
        stop_project_emulator(find_project_emulator())
        print("Stopped project emulator (if running).")
    elif args.cmd == "reset":
        reset_debugger(args.port)


if __name__ == "__main__":
    main()
