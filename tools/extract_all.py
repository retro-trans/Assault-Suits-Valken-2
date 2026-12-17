#!/usr/bin/env python3
"""Extract all Japanese text from Assault Suits Valken 2 (ELS.BIN, PRM.BIN, SLPS_008.54)."""

import json
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from taz_archive import parse_taz, SECTOR_SIZE

DISC_DIR = "work/source/disc"
OUT_DIR = "work/source"
TRANS_DIR = "work/translation/en"


def has_jp_bytes(raw: bytes) -> bool:
    """Detect any Shift-JIS 2-byte char or half-width katakana (0xA1..0xDF)."""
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


def extract_els():
    _, entries = parse_taz(os.path.join(DISC_DIR, "ELS.TAZ"))
    bf = open(os.path.join(DISC_DIR, "ELS.BIN"), "rb")

    files_data = []
    unique_map = {}  # jp_text -> unique_id
    unique_list = []

    total_occ = 0
    for e in entries:
        idx = e["index"]
        bf.seek(e["sector"] * SECTOR_SIZE)
        d = bf.read(e["size"])
        h = struct.unpack_from("<8I", d, 0)
        assert h[4] == 0x20 and h[7] + h[3] == len(d), f"Bad ELS header in {idx}"
        n_str = h[2]
        sec3 = struct.unpack_from(f"<{n_str}H", d, h[6])
        pool = d[h[7] :]

        file_rows = []
        for str_id, off in enumerate(sec3):
            end = pool.find(b"\x00", off)
            if end == -1:
                end = len(pool)
            raw = pool[off:end]
            if not has_jp_bytes(raw):
                continue
            text = raw.decode("cp932")
            if text not in unique_map:
                uid = f"U{len(unique_list):04d}"
                unique_map[text] = uid
                unique_list.append(
                    {
                        "id": uid,
                        "jp": text,
                        "en": "",
                        "first_file": idx,
                        "first_str_id": str_id,
                        "occurrences": 0,
                        "files": [],
                    }
                )
            uid = unique_map[text]
            uentry = unique_list[int(uid[1:])]
            uentry["occurrences"] += 1
            if idx not in uentry["files"]:
                uentry["files"].append(idx)

            file_rows.append(
                {
                    "str_id": str_id,
                    "uid": uid,
                    "orig_offset": off,
                    "orig_bytes": len(raw),
                    "jp": text,
                }
            )
            total_occ += 1

        if file_rows:
            files_data.append(
                {
                    "file_index": idx,
                    "total_sec3": n_str,
                    "orig_pool_size": h[3],
                    "jp_count": len(file_rows),
                    "rows": file_rows,
                }
            )

    bf.close()
    return {
        "file_count": len(files_data),
        "total_occurrences": total_occ,
        "unique_count": len(unique_list),
        "unique_strings": unique_list,
        "files": files_data,
    }


def extract_prm():
    _, entries = parse_taz(os.path.join(DISC_DIR, "PRM.TAZ"))
    bf = open(os.path.join(DISC_DIR, "PRM.BIN"), "rb")

    def read_entry(idx):
        e = entries[idx]
        bf.seek(e["sector"] * SECTOR_SIZE)
        return bf.read(e["size"])

    d642 = read_entry(642)
    pilots = []
    for rec_idx in range(32):
        rec = d642[rec_idx * 132 : (rec_idx + 1) * 132]
        fn_raw = rec[0x5E:0x6F].split(b"\x00")[0]
        ln_raw = rec[0x6F:0x80].split(b"\x00")[0]
        # Verify matches PRM/{610+rec_idx}.bin
        indiv = read_entry(610 + rec_idx)
        assert indiv[0x5E:0x80] == rec[0x5E:0x80], f"Mismatch in PRM pilot {rec_idx}"
        pilots.append(
            {
                "id": f"P{rec_idx:02d}",
                "rec_idx": rec_idx,
                "indiv_file_idx": 610 + rec_idx,
                "first_jp": fn_raw.decode("cp932"),
                "last_jp": ln_raw.decode("cp932"),
                "first_en": "",
                "last_en": "",
                "max_bytes": 16,
            }
        )
    bf.close()
    return pilots


def extract_exe():
    exe = open(os.path.join(DISC_DIR, "SLPS_008.54"), "rb").read()
    body = exe[0x800:]
    # Known JP strings in SLPS_008.54
    items = [
        {"id": "EXE00", "vram": "0x80010E4C", "offset": 0x0E4C, "max_bytes": 64},
        {"id": "EXE01", "vram": "0x80010EB0", "offset": 0x0EB0, "max_bytes": 8},
    ]
    for it in items:
        raw = body[it["offset"] : it["offset"] + it["max_bytes"]].split(b"\x00")[0]
        it["jp"] = raw.decode("cp932")
        it["en"] = ""
    return items


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(TRANS_DIR, exist_ok=True)

    els = extract_els()
    prm = extract_prm()
    exe = extract_exe()

    # Save full source extraction (gitignored under work/source/)
    with open(os.path.join(OUT_DIR, "els_extracted.json"), "w", encoding="utf-8") as f:
        json.dump(els, f, ensure_ascii=False, indent=2)

    # Save working translation files (gitignored *_work.json)
    with open(os.path.join(TRANS_DIR, "els_strings_work.json"), "w", encoding="utf-8") as f:
        json.dump(els["unique_strings"], f, ensure_ascii=False, indent=2)
    with open(os.path.join(TRANS_DIR, "prm_pilots_work.json"), "w", encoding="utf-8") as f:
        json.dump(prm, f, ensure_ascii=False, indent=2)
    with open(os.path.join(TRANS_DIR, "exe_strings_work.json"), "w", encoding="utf-8") as f:
        json.dump(exe, f, ensure_ascii=False, indent=2)

    # Categorize ELS unique strings for visibility
    dialogue = sum(1 for u in els["unique_strings"] if u["jp"].startswith("【"))
    print(f"ELS: {els['file_count']} files, {els['total_occurrences']} total occurrences, {els['unique_count']} unique strings ({dialogue} speaker-tagged dialogue)")
    print(f"PRM: {len(prm)} pilot records (mirrored in PRM/0642.bin and PRM/0610..0641.bin)")
    print(f"EXE: {len(exe)} strings in SLPS_008.54")


if __name__ == "__main__":
    main()
