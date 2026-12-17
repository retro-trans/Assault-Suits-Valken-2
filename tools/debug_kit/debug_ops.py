#!/usr/bin/env python3
"""In-game debug operations: safe halt, function tracer, hot reload, and ELS scene preview."""

import argparse
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import game_addrs as A
from gdb_client import DEFAULT_PORT, GDBClient


def is_safe_to_patch(gdb: GDBClient, protected_ranges) -> tuple:
    """Check PC, RA, and top 256 bytes of stack against code ranges we intend to overwrite."""
    regs = gdb.read_regs()
    pc, ra, sp = regs["pc"], regs["ra"], regs["sp"]

    def in_protected(addr):
        for lo, size in protected_ranges:
            if lo <= addr < lo + size:
                return True
        return False

    if in_protected(pc):
        return False, f"PC 0x{pc:08X} inside patch range"
    if in_protected(ra):
        return False, f"RA 0x{ra:08X} inside patch range"

    if 0x80000000 <= sp <= 0x801FFF00:
        stack = gdb.read_mem(sp, 256)
        for off in range(0, 256, 4):
            w = struct.unpack_from("<I", stack, off)[0]
            if in_protected(w):
                return False, f"Stack[+0x{off:X}]=0x{w:08X} points into patch range"
    return True, "safe"


def hot_reload_exe(gdb: GDBClient, patched_exe_path: str, orig_exe_path: str):
    """Hot-reload VWF hooks, left-aligned ASCII font, and EXE diffs into running RAM safely."""
    orig = open(orig_exe_path, "rb").read()[A.EXE_HEADER_SIZE :]
    new = open(patched_exe_path, "rb").read()[A.EXE_HEADER_SIZE :]
    assert len(orig) == len(new)

    ok, reason = is_safe_to_patch(gdb, A.VWF_PATCH_SITES)
    if not ok:
        raise RuntimeError(f"Unsafe halt for hot reload: {reason}")

    # Only write bytes that actually differ (skipping BSS >= 0x80091490)
    limit = A.BSS_START_ADDR - A.EXE_LOAD_ADDR
    i = 0
    writes = 0
    while i < limit:
        if orig[i] != new[i]:
            start = i
            while i < limit and orig[i] != new[i]:
                i += 1
            gdb.write_mem(A.EXE_LOAD_ADDR + start, new[start:i])
            writes += 1
        else:
            i += 1
    print(f"Hot-reloaded {writes} modified region(s) from {patched_exe_path}")


def trace_calls(gdb: GDBClient, addrs, max_hits=30):
    """Set breakpoints on candidate addresses and print first hits with caller ($ra) and $a0..$a2."""
    for a in addrs:
        gdb.set_bp(a)
    seen = set()
    try:
        for _ in range(max_hits):
            gdb.cont_and_wait()
            r = gdb.read_regs()
            key = (r["pc"], r["ra"])
            if key not in seen:
                seen.add(key)
                a0_preview = ""
                if 0x80010000 <= r["a0"] <= 0x801F0000:
                    try:
                        b = gdb.read_mem(r["a0"], 16)
                        a0_preview = f" [a0]={b.hex()}"
                    except Exception:
                        pass
                print(
                    f"HIT 0x{r['pc']:08X} caller=0x{r['ra']:08X} "
                    f"a0=0x{r['a0']:08X} a1=0x{r['a1']:08X} a2=0x{r['a2']:08X}{a0_preview}"
                )
    finally:
        for a in addrs:
            gdb.clear_bp(a)


def main():
    ap = argparse.ArgumentParser(description="Assault Suits Valken 2 GDB debug operations")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_hr = sub.add_parser("hot-reload", help="Hot-reload patched SLPS_008.54 into RAM")
    p_hr.add_argument("--orig", default="work/source/disc/SLPS_008.54")
    p_hr.add_argument("--patched", required=True)

    p_tr = sub.add_parser("trace", help="Trace calls to hex addresses")
    p_tr.add_argument("addrs", nargs="+", help="Hex addresses e.g. 0x80025BE0")
    p_tr.add_argument("--hits", type=int, default=20)

    args = ap.parse_args()
    with GDBClient(port=args.port) as gdb:
        if args.cmd == "hot-reload":
            hot_reload_exe(gdb, args.patched, args.orig)
        elif args.cmd == "trace":
            trace_calls(gdb, [int(x, 16) for x in args.addrs], max_hits=args.hits)


if __name__ == "__main__":
    main()
