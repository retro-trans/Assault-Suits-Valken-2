#!/usr/bin/env python3
"""Coverage scanner: compares Shift-JIS / half-width katakana runs across original vs built disc files."""

import argparse
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from taz_archive import parse_taz, SECTOR_SIZE


def has_jp_bytes(raw: bytes) -> bool:
    i = 0
    n = len(raw)
    while i < n:
        b = raw[i]
        if (0x81 <= b <= 0x9F or 0xE0 <= b <= 0xEA) and i + 1 < n:
            b2 = raw[i + 1]
            if (0x40 <= b2 <= 0x7E) or (0x80 <= b2 <= 0xFC):
                return True
            i += 1
        elif 0xA1 <= b <= 0xDF:
            return True
        else:
            i += 1
    return False


def scan_disc_dir(disc_dir: str):
    report = {}

    # 1. ELS.BIN (exact sec3 string table scan)
    _, els_entries = parse_taz(os.path.join(disc_dir, "ELS.TAZ"))
    els_bf = open(os.path.join(disc_dir, "ELS.BIN"), "rb")
    els_jp = 0
    els_files_with_jp = 0
    for e in els_entries:
        els_bf.seek(e["sector"] * SECTOR_SIZE)
        d = els_bf.read(e["size"])
        h = struct.unpack_from("<8I", d, 0)
        sec3 = struct.unpack_from(f"<{h[2]}H", d, h[6])
        pool = d[h[7] :]
        f_cnt = 0
        for off in sec3:
            end = pool.find(b"\x00", off)
            if end == -1:
                end = len(pool)
            if has_jp_bytes(pool[off:end]):
                f_cnt += 1
        if f_cnt:
            els_files_with_jp += 1
            els_jp += f_cnt
    els_bf.close()
    report["ELS"] = {"files_with_jp": els_files_with_jp, "jp_strings": els_jp}

    # 2. PRM.BIN (pilot records 0..31 in 0642.bin and 0610..0641.bin)
    _, prm_entries = parse_taz(os.path.join(disc_dir, "PRM.TAZ"))
    prm_bf = open(os.path.join(disc_dir, "PRM.BIN"), "rb")

    def read_prm(idx):
        e = prm_entries[idx]
        prm_bf.seek(e["sector"] * SECTOR_SIZE)
        return prm_bf.read(e["size"])

    d642 = read_prm(642)
    prm_jp = 0
    for r in range(32):
        rec = d642[r * 132 : (r + 1) * 132]
        if has_jp_bytes(rec[0x5E:0x6F].split(b"\x00")[0]):
            prm_jp += 1
        if has_jp_bytes(rec[0x6F:0x80].split(b"\x00")[0]):
            prm_jp += 1
    prm_bf.close()
    report["PRM"] = {"jp_name_fields": prm_jp}

    # 3. SLPS_008.54 known JP strings
    exe = open(os.path.join(disc_dir, "SLPS_008.54"), "rb").read()[0x800:]
    exe_jp = 0
    for off, sz in [(0x0E4C, 64), (0x0EB0, 8)]:
        if has_jp_bytes(exe[off : off + sz].split(b"\x00")[0]):
            exe_jp += 1
    report["EXE"] = {"jp_strings": exe_jp}

    return report


def main():
    ap = argparse.ArgumentParser(description="Coverage scan of original or built disc dir")
    ap.add_argument("disc_dir", nargs="?", default="work/source/disc")
    args = ap.parse_args()
    rep = scan_disc_dir(args.disc_dir)
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
