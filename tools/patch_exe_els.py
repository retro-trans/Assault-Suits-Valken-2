#!/usr/bin/env python3
"""Fast incremental EXE + ELS patcher: copies latest BIN (keeping all 26 patched ACT FMVs & TIMs)
and updates SLPS_008.54, ELS.BIN (in-place at LBA 14984), and ELS.TAZ with valid EDC/ECC."""

import argparse
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_patch import build_patched_els, build_patched_exe, patch_iso_dir_entry, write_file_to_bin
from psx_iso import PSXDisc, USER_DATA_SIZE


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="Source .bin path")
    ap.add_argument("--version", required=True, help="New version string e.g. 0.2.5")
    args = ap.parse_args()

    out_base = f"valken2_en_v{args.version}"
    dst_bin = os.path.join("work", "output", f"{out_base}.bin")
    dst_cue = os.path.join("work", "output", f"{out_base}.cue")

    new_exe = build_patched_exe()
    new_els_bin, new_els_taz = build_patched_els()

    print(f"Copying {args.src} -> {dst_bin} ...")
    shutil.copy2(args.src, dst_bin)

    with PSXDisc(dst_bin) as disc:
        pvd, files = disc.list_files()
    by_path = {f["path"]: f for f in files}

    with open(dst_bin, "r+b") as bf:
        # 1. SLPS_008.54
        write_file_to_bin(bf, by_path["SLPS_008.54"]["lba"], new_exe)

        # 2. ELS.TAZ
        e_taz = by_path["ELS.TAZ"]
        taz_secs = (len(new_els_taz) + USER_DATA_SIZE - 1) // USER_DATA_SIZE
        assert taz_secs <= e_taz["sectors"], f"ELS.TAZ overflowed {e_taz['sectors']} sectors!"
        write_file_to_bin(bf, e_taz["lba"], new_els_taz)
        patch_iso_dir_entry(bf, pvd["root_lba"], pvd["root_size"], "ELS.TAZ", e_taz["lba"], len(new_els_taz))

        # 3. ELS.BIN (in-place at original LBA 14984!)
        e_els = by_path["ELS.BIN"]
        els_secs = (len(new_els_bin) + USER_DATA_SIZE - 1) // USER_DATA_SIZE
        assert els_secs <= e_els["sectors"], f"ELS.BIN overflowed {e_els['sectors']} sectors ({els_secs})!"
        padded_els = new_els_bin + b"\x00" * ((e_els["sectors"] - els_secs) * USER_DATA_SIZE)
        write_file_to_bin(bf, e_els["lba"], padded_els)
        patch_iso_dir_entry(bf, pvd["root_lba"], pvd["root_size"], "ELS.BIN", e_els["lba"], len(new_els_bin))
        print(f"Wrote ELS.BIN IN-PLACE at LBA {e_els['lba']} ({els_secs}/{e_els['sectors']} sectors)")

    with open(dst_cue, "w", encoding="ascii", newline="\r\n") as cf:
        cf.write(f'FILE "{out_base}.bin" BINARY\n')
        cf.write("  TRACK 01 MODE2/2352\n")
        cf.write("    INDEX 01 00:00:00\n")

    print(f"Built {dst_bin} and {dst_cue} successfully!")


if __name__ == "__main__":
    main()
