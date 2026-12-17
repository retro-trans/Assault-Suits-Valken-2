#!/usr/bin/env python3
"""Boot valken2_en_v0.2.0.cue in portable muted DuckStation and verify VWF + RAM via PINE IPC."""

import os
import struct
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import game_addrs as A
from pine_client import DEFAULT_PORT, PINEClient

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EMU_EXE = os.path.join(PROJECT_ROOT, "work", "emulator", "duckstation", "duckstation-qt-x64-ReleaseLTCG.exe")
CUE_PATH = os.path.join(PROJECT_ROOT, "work", "output", "valken2_en_v0.2.0.cue")


def main():
    assert os.path.isfile(EMU_EXE), f"Missing {EMU_EXE}"
    assert os.path.isfile(CUE_PATH), f"Missing {CUE_PATH}"

    proc = subprocess.Popen(
        [EMU_EXE, "-batch", "-fastboot", CUE_PATH],
        cwd=os.path.dirname(EMU_EXE),
    )
    print(f"Launched portable DuckStation PID={proc.pid} (muted, PINE port {DEFAULT_PORT})")

    try:
        # Wait for PINE IPC to come up and game EXE to load into RAM
        pine = None
        for attempt in range(30):
            time.sleep(0.5)
            try:
                c = PINEClient(port=DEFAULT_PORT, timeout=1.0)
                c.connect()
                pine = c
                print(f"PINE connected after {(attempt+1)*0.5:.1f}s!")
                break
            except OSError:
                continue

        if pine is None:
            print("ERROR: Could not connect to DuckStation PINE IPC on port", DEFAULT_PORT)
            return 1

        # Wait up to 15s for SLPS_008.54 to load into 0x80010000..0x80091800
        loaded = False
        for sec in range(30):
            mc_bytes = pine.read_mem(A.ADDR_MC_TITLE_SJIS, 28)
            if b"ASSAULT SUITS VALKEN 2" in mc_bytes:
                loaded = True
                print(f"SLPS_008.54 loaded in RAM after {(sec+1)*0.5:.1f}s!")
                break
            time.sleep(0.5)

        if not loaded:
            print("WARNING: SLPS_008.54 title not yet seen at 0x80010E4C; raw=", mc_bytes)
            return 2

        # Verify VWF hooks & width table in live PS1 RAM!
        p1 = struct.unpack("<4I", pine.read_mem(0x80015560, 16))
        p2 = struct.unpack("<2I", pine.read_mem(0x800157BC, 8))
        vwf_tbl = pine.read_mem(A.VWF_TABLE_ADDR, 16)
        mc_str = pine.read_mem(A.ADDR_MC_TITLE_SJIS, 32).split(b"\x00")[0].decode("ascii", "replace")
        print(f"Live RAM 0x80010E4C (MC title): {mc_str!r}")
        print(f"Live RAM 0x80015560 (VWF patch 1): {[hex(x) for x in p1]}")
        print(f"Live RAM 0x800157BC (VWF patch 2): {[hex(x) for x in p2]}")
        print(f"Live RAM 0x80087900 (VWF widths[:16]): {list(vwf_tbl)}")

        # Let it run a few more seconds to reach title/menus and verify no crash
        time.sleep(5.0)
        st = pine.status()
        print(f"Emulator PINE status after 5s runtime: {st} (0=Running)")

        # Save a savestate to slot 1 for offline inspection
        pine.save_state(1)
        time.sleep(0.5)
        print("Saved DuckStation savestate to slot 1.")
        pine.close()
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
        print("Stopped portable DuckStation cleanly.")


if __name__ == "__main__":
    sys.exit(main())
