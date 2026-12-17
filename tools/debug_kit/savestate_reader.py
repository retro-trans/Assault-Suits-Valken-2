#!/usr/bin/env python3
"""Offline DuckStation savestate (.sav) reader & RAM differ using DuckStation's own zstd.dll."""

import argparse
import ctypes
import os
import struct

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ZSTD_DLL = os.path.join(PROJECT_ROOT, "work", "emulator", "duckstation", "zstd.dll")


def decompress_zstd(blob: bytes) -> bytes:
    """Decompress a zstd frame using DuckStation's bundled zstd.dll (64-bit) or fallback."""
    if not os.path.isfile(ZSTD_DLL):
        raise FileNotFoundError(f"zstd.dll not found at {ZSTD_DLL}")
    lib = ctypes.CDLL(ZSTD_DLL)
    lib.ZSTD_getFrameContentSize.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    lib.ZSTD_getFrameContentSize.restype = ctypes.c_uint64
    lib.ZSTD_decompress.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t]
    lib.ZSTD_decompress.restype = ctypes.c_size_t

    dst_size = lib.ZSTD_getFrameContentSize(blob, len(blob))
    if dst_size == 0 or dst_size >= 0xFFFFFFFFFFFFFFFE:
        raise RuntimeError(f"Invalid zstd frame content size: {dst_size}")
    out = ctypes.create_string_buffer(dst_size)
    ret = lib.ZSTD_decompress(out, dst_size, blob, len(blob))
    return out.raw[:ret]


def parse_duckstation_savestate(sav_path: str):
    """Parse DuckStation .sav header and locate compressed state data."""
    raw = open(sav_path, "rb").read()
    # DuckStation savestates start with magic 0x43535344 ('DSSC') or similar header
    magic = raw[:4]
    # Scan for zstd magic 28 B5 2F FD
    z_off = raw.find(b"\x28\xb5\x2f\xfd")
    return {
        "path": sav_path,
        "size": len(raw),
        "magic": magic.hex(),
        "zstd_offset": z_off,
    }


def diff_ram_files(path_a: str, path_b: str, max_diffs: int = 40):
    """Diff two 2MB PS1 main RAM dumps and highlight words that became 0x80xxxxxx pointers."""
    a = open(path_a, "rb").read()
    b = open(path_b, "rb").read()
    n = min(len(a), len(b))
    ptr_changes = []
    for off in range(0, n - 3, 4):
        wa = struct.unpack_from("<I", a, off)[0]
        wb = struct.unpack_from("<I", b, off)[0]
        if wa != wb and (0x80010000 <= wb <= 0x801FFFFF):
            ptr_changes.append((0x80000000 + off, wa, wb))
    print(f"Words that changed to 0x80xxxxxx pointers: {len(ptr_changes)}")
    for addr, wa, wb in ptr_changes[:max_diffs]:
        print(f"  0x{addr:08X}: 0x{wa:08X} -> 0x{wb:08X}")


def main():
    ap = argparse.ArgumentParser(description="DuckStation savestate inspector & RAM differ")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_info = sub.add_parser("info")
    p_info.add_argument("sav")
    p_diff = sub.add_parser("diff")
    p_diff.add_argument("ram_a")
    p_diff.add_argument("ram_b")
    args = ap.parse_args()
    if args.cmd == "info":
        print(parse_duckstation_savestate(args.sav))
    elif args.cmd == "diff":
        diff_ram_files(args.ram_a, args.ram_b)


if __name__ == "__main__":
    main()
