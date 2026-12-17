#!/usr/bin/env python3
"""Fast incremental EXE-only patcher: copies latest BIN and updates SLPS_008.54 with valid EDC/ECC."""

import argparse
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_patch import build_patched_exe, write_file_to_bin
from psx_iso import PSXDisc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="Source .bin path")
    ap.add_argument("--version", required=True, help="New version string e.g. 0.2.4")
    args = ap.parse_args()

    out_base = f"valken2_en_v{args.version}"
    dst_bin = os.path.join("work", "output", f"{out_base}.bin")
    dst_cue = os.path.join("work", "output", f"{out_base}.cue")

    print(f"Copying {args.src} -> {dst_bin} ...")
    shutil.copy2(args.src, dst_bin)

    new_exe = build_patched_exe()
    with PSXDisc(dst_bin) as disc:
        _, files = disc.list_files()
    e_exe = [f for f in files if f["path"] == "SLPS_008.54"][0]

    with open(dst_bin, "r+b") as bf:
        write_file_to_bin(bf, e_exe["lba"], new_exe)

    with open(dst_cue, "w", encoding="ascii", newline="\r\n") as cf:
        cf.write(f'FILE "{out_base}.bin" BINARY\n')
        cf.write("  TRACK 01 MODE2/2352\n")
        cf.write("    INDEX 01 00:00:00\n")

    print(f"Built {dst_bin} and {dst_cue} with updated SLPS_008.54!")


if __name__ == "__main__":
    main()
