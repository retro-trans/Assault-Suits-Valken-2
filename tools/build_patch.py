#!/usr/bin/env python3
"""Build patched Assault Suits Valken 2 PS1 BIN/CUE image with VWF and English translation."""

import argparse
import json
import os
import shutil
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psx_edc_ecc import rebuild_mode2_form1_sector
from psx_iso import PSXDisc, SECTOR_SIZE as RAW_SECTOR_SIZE, USER_DATA_SIZE
from taz_archive import HASH_TABLE_END, SECTOR_SIZE, lzss_compress, lzss_decompress, parse_taz
from vwf_patch import apply_vwf_patch

ORIG_BIN = "Assault Suits Valken 2 (Japan).bin"
DISC_DIR = "work/source/disc"
TRANS_DIR = "work/translation/en"


def encode_game_text(s: str) -> bytes:
    """Encode translated string: ASCII + Shift-JIS '▼' (0x81A5)."""
    out = bytearray()
    for ch in s:
        if ch == "▼":
            out.extend(b"\x81\xa5")
        elif ch == "\n" or (0x20 <= ord(ch) <= 0x7E):
            out.append(ord(ch))
        else:
            raise ValueError(f"Unsupported character {ch!r} (U+{ord(ch):04X}) in {s!r}")
    return bytes(out)


def build_patched_exe():
    raw = open(os.path.join(DISC_DIR, "SLPS_008.54"), "rb").read()
    patched, _ = apply_vwf_patch(raw)
    buf = bytearray(patched)

    exe_trans = json.load(open(os.path.join(TRANS_DIR, "exe_strings_work.json"), encoding="utf-8"))
    for it in exe_trans:
        en = it["en"]
        if not en:
            continue
        enc = encode_game_text(en)
        max_b = it["max_bytes"]
        assert len(enc) < max_b, f"EXE string {it['id']} too long ({len(enc)} >= {max_b})"
        off = 0x800 + it["offset"]
        buf[off : off + max_b] = enc + b"\x00" * (max_b - len(enc))

    assert len(buf) == len(raw)
    return bytes(buf)


def build_patched_prm():
    _, entries = parse_taz(os.path.join(DISC_DIR, "PRM.TAZ"))
    prm_bin = bytearray(open(os.path.join(DISC_DIR, "PRM.BIN"), "rb").read())
    pilots = json.load(open(os.path.join(TRANS_DIR, "prm_pilots_work.json"), encoding="utf-8"))

    def write_name_pair(base_off, fn_en, ln_en):
        fn_b = encode_game_text(fn_en)
        ln_b = encode_game_text(ln_en)
        assert len(fn_b) <= 16 and len(ln_b) <= 16
        prm_bin[base_off + 0x5E : base_off + 0x6F] = fn_b + b"\x00" * (17 - len(fn_b))
        prm_bin[base_off + 0x6F : base_off + 0x80] = ln_b + b"\x00" * (17 - len(ln_b))

    sec_642 = entries[642]["sector"] * SECTOR_SIZE
    for p in pilots:
        rec_idx = p["rec_idx"]
        fn_en = p["first_en"]
        ln_en = p["last_en"]
        # Update PRM/0642.bin
        write_name_pair(sec_642 + rec_idx * 132, fn_en, ln_en)
        # Update individual PRM/{610+rec_idx}.bin
        sec_indiv = entries[p["indiv_file_idx"]]["sector"] * SECTOR_SIZE
        write_name_pair(sec_indiv, fn_en, ln_en)

    return bytes(prm_bin)


ASCII_UI_FIXES = {
    b"                 ANTI-AIRCRFT GUN X4": b"                 ANTI-AIRCRAFT GUN X4",
    b"  NO  USEABLE  ITEM\n  IN  COCKPIT...": b"  NO  USABLE  ITEM\n  IN  COCKPIT...",
    b"    DEF;": b"    DEF:",
}


def build_patched_data_tims():
    """Patch the 4 translated 4-bpp TIMs in-place inside DATA.BIN (exact size match)."""
    _, entries = parse_taz(os.path.join(DISC_DIR, "DATA.TAZ"))
    tim_dir = "work/ui/patched_tims"
    patches = []
    for idx in (211, 569, 821, 839):
        p = os.path.join(tim_dir, f"DATA_{idx:04d}.tim")
        if os.path.isfile(p):
            raw = open(p, "rb").read()
            e = entries[idx]
            assert len(raw) == e["size"], f"TIM DATA_{idx:04d} size mismatch!"
            patches.append((idx, e["sector"], raw))
    return patches


def build_patched_els():
    dec_taz, entries = parse_taz(os.path.join(DISC_DIR, "ELS.TAZ"))
    orig_bin = open(os.path.join(DISC_DIR, "ELS.BIN"), "rb").read()
    els_trans = json.load(open(os.path.join(TRANS_DIR, "els_strings_work.json"), encoding="utf-8"))

    # Map jp_text -> encoded en bytes
    trans_map = {}
    untranslated = 0
    for row in els_trans:
        if row["en"]:
            trans_map[row["jp"]] = encode_game_text(row["en"])
        else:
            untranslated += 1
    if untranslated:
        print(f"WARNING: {untranslated} ELS strings still untranslated!")

    new_bin = bytearray()
    new_taz_dec = bytearray(dec_taz)
    max_pool = 0

    for e in entries:
        idx = e["index"]
        d = orig_bin[e["sector"] * SECTOR_SIZE : e["sector"] * SECTOR_SIZE + e["size"]]
        h = list(struct.unpack_from("<8I", d, 0))
        n_str = h[2]
        sec3 = list(struct.unpack_from(f"<{n_str}H", d, h[6]))
        orig_pool = d[h[7] :]

        # Rebuild string pool with suffix deduplication so ELS.BIN fits in-place at original LBA 14984!
        resolved = []
        for off in sec3:
            end = orig_pool.find(b"\x00", off)
            if end == -1:
                end = len(orig_pool)
            raw = orig_pool[off:end]
            new_raw = ASCII_UI_FIXES.get(raw, raw)
            if new_raw == raw:
                try:
                    jp_str = raw.decode("cp932")
                    if jp_str in trans_map:
                        new_raw = trans_map[jp_str]
                except UnicodeDecodeError:
                    pass
            resolved.append(new_raw)

        # Sort unique strings longest-first so shorter strings reuse matching suffixes (including NUL)!
        uniq_sorted = sorted(set(resolved), key=len, reverse=True)
        new_pool = bytearray()
        dedup = {}
        for s in uniq_sorted:
            s_nul = s + b"\x00"
            found = new_pool.find(s_nul)
            if found != -1:
                dedup[s] = found
            else:
                cur_off = len(new_pool)
                assert cur_off <= 0xFFFF, f"ELS/{idx:04d} string pool exceeded 64KB!"
                dedup[s] = cur_off
                new_pool.extend(s_nul)
        new_sec3 = [dedup[s] for s in resolved]

        if len(new_pool) > max_pool:
            max_pool = len(new_pool)

        h[3] = len(new_pool)
        rebuilt = (
            struct.pack("<8I", *h)
            + d[0x20 : h[6]]
            + struct.pack(f"<{n_str}H", *new_sec3)
            + bytes(new_pool)
        )

        cur_sector = len(new_bin) // SECTOR_SIZE
        struct.pack_into("<II", new_taz_dec, HASH_TABLE_END + idx * 8, cur_sector, len(rebuilt))

        new_bin.extend(rebuilt)
        rem = len(rebuilt) % SECTOR_SIZE
        if rem:
            new_bin.extend(b"\x00" * (SECTOR_SIZE - rem))

    new_taz_comp = lzss_compress(bytes(new_taz_dec))
    assert lzss_decompress(new_taz_comp) == bytes(new_taz_dec), "LZSS round-trip mismatch!"
    print(
        f"Rebuilt ELS.BIN: {len(orig_bin):,} -> {len(new_bin):,} bytes "
        f"({len(new_bin)//SECTOR_SIZE} sectors, max pool={max_pool:,} B)"
    )
    print(f"Rebuilt ELS.TAZ: {os.path.getsize(os.path.join(DISC_DIR, 'ELS.TAZ')):,} -> {len(new_taz_comp):,} bytes")
    return bytes(new_bin), new_taz_comp


def patch_iso_dir_entry(bin_file, root_lba, root_size, target_name, new_lba, new_size):
    """Update LBA and file size (both LE and BE) in ISO9660 root directory and recompute EDC/ECC."""
    target_upper = target_name.upper().encode("ascii")
    n_secs = (root_size + USER_DATA_SIZE - 1) // USER_DATA_SIZE
    for s in range(n_secs):
        lba = root_lba + s
        bin_file.seek(lba * RAW_SECTOR_SIZE)
        raw_sec = bin_file.read(RAW_SECTOR_SIZE)
        data = bytearray(raw_sec[0x18:0x818])
        pos = 0
        modified = False
        while pos < USER_DATA_SIZE:
            rec_len = data[pos]
            if rec_len == 0:
                break
            name_len = data[pos + 32]
            raw_name = data[pos + 33 : pos + 33 + name_len]
            clean_name = raw_name.split(b";")[0]
            if clean_name == target_upper:
                struct.pack_into("<I", data, pos + 2, new_lba)
                struct.pack_into(">I", data, pos + 6, new_lba)
                struct.pack_into("<I", data, pos + 10, new_size)
                struct.pack_into(">I", data, pos + 14, new_size)
                modified = True
                break
            pos += rec_len
        if modified:
            rebuilt = rebuild_mode2_form1_sector(raw_sec, bytes(data))
            bin_file.seek(lba * RAW_SECTOR_SIZE)
            bin_file.write(rebuilt)
            return
    raise RuntimeError(f"ISO9660 directory entry not found: {target_name}")


def write_file_to_bin(bin_file, start_lba, data: bytes):
    """Write Form 1 file data into BIN image starting at start_lba with valid EDC/ECC."""
    n_secs = (len(data) + USER_DATA_SIZE - 1) // USER_DATA_SIZE
    for s in range(n_secs):
        lba = start_lba + s
        bin_file.seek(lba * RAW_SECTOR_SIZE)
        orig_raw = bin_file.read(RAW_SECTOR_SIZE)
        chunk = data[s * USER_DATA_SIZE : (s + 1) * USER_DATA_SIZE]
        if len(chunk) < USER_DATA_SIZE:
            chunk = chunk + b"\x00" * (USER_DATA_SIZE - len(chunk))
        rebuilt = rebuild_mode2_form1_sector(orig_raw, chunk)
        bin_file.seek(lba * RAW_SECTOR_SIZE)
        bin_file.write(rebuilt)


def main():
    ap = argparse.ArgumentParser(description="Build patched PS1 BIN/CUE image")
    ap.add_argument("--version", default="0.1.0")
    ap.add_argument("--stage-dir", default="work/output/stage_disc")
    args = ap.parse_args()

    os.makedirs("work/output", exist_ok=True)
    os.makedirs(args.stage_dir, exist_ok=True)

    new_exe = build_patched_exe()
    new_prm = build_patched_prm()
    new_els_bin, new_els_taz = build_patched_els()

    # Save staged files for coverage_scan.py
    open(os.path.join(args.stage_dir, "SLPS_008.54"), "wb").write(new_exe)
    open(os.path.join(args.stage_dir, "PRM.BIN"), "wb").write(new_prm)
    shutil.copy2(os.path.join(DISC_DIR, "PRM.TAZ"), os.path.join(args.stage_dir, "PRM.TAZ"))
    open(os.path.join(args.stage_dir, "ELS.BIN"), "wb").write(new_els_bin)
    open(os.path.join(args.stage_dir, "ELS.TAZ"), "wb").write(new_els_taz)

    # Read disc table
    with PSXDisc(ORIG_BIN) as disc:
        pvd, files = disc.list_files()
    by_path = {f["path"]: f for f in files}

    out_base = f"valken2_en_v{args.version}"
    out_bin = os.path.join("work/output", f"{out_base}.bin")
    out_cue = os.path.join("work/output", f"{out_base}.cue")

    print(f"Copying {ORIG_BIN} -> {out_bin} ...")
    shutil.copy2(ORIG_BIN, out_bin)

    with open(out_bin, "r+b") as bf:
        # 1. SLPS_008.54 (in-place)
        e_exe = by_path["SLPS_008.54"]
        write_file_to_bin(bf, e_exe["lba"], new_exe)

        # 2. PRM.BIN (in-place)
        e_prm = by_path["PRM.BIN"]
        write_file_to_bin(bf, e_prm["lba"], new_prm)

        # 2b. DATA.BIN 4 translated TIMs (in-place at exact subfile sectors!)
        e_data = by_path["DATA.BIN"]
        tim_patches = build_patched_data_tims()
        for idx, sub_sec, raw_tim in tim_patches:
            write_file_to_bin(bf, e_data["lba"] + sub_sec, raw_tim)
        print(f"Patched {len(tim_patches)} translated TIM textures in-place inside DATA.BIN")

        # 3. ELS.TAZ (check fits in original 4 sectors; relocate to DUMMY.DA if needed)
        e_taz = by_path["ELS.TAZ"]
        taz_secs = (len(new_els_taz) + USER_DATA_SIZE - 1) // USER_DATA_SIZE
        dummy_cursor = by_path["DUMMY.DA"]["lba"]
        if taz_secs <= e_taz["sectors"]:
            taz_lba = e_taz["lba"]
        else:
            taz_lba = dummy_cursor
            dummy_cursor += taz_secs
        write_file_to_bin(bf, taz_lba, new_els_taz)
        patch_iso_dir_entry(bf, pvd["root_lba"], pvd["root_size"], "ELS.TAZ", taz_lba, len(new_els_taz))

        # 4. ELS.BIN (write in-place at original LBA 14984 when <= orig sectors; zero trailing slack!)
        e_els = by_path["ELS.BIN"]
        els_secs = (len(new_els_bin) + USER_DATA_SIZE - 1) // USER_DATA_SIZE
        if els_secs <= e_els["sectors"]:
            els_lba = e_els["lba"]
            # Pad to full original sector count with zeros so 0 old Japanese bytes remain on disc
            padded_els = new_els_bin + b"\x00" * ((e_els["sectors"] - els_secs) * USER_DATA_SIZE)
            write_file_to_bin(bf, els_lba, padded_els)
            print(f"Wrote ELS.BIN IN-PLACE at original LBA {els_lba} ({els_secs}/{e_els['sectors']} sectors)")
        else:
            els_lba = dummy_cursor
            dummy_cursor += els_secs
            write_file_to_bin(bf, els_lba, new_els_bin)
            print(f"Relocated ELS.BIN to LBA {els_lba} ({els_secs} sectors)")
        patch_iso_dir_entry(bf, pvd["root_lba"], pvd["root_size"], "ELS.BIN", els_lba, len(new_els_bin))

    with open(out_cue, "w", encoding="ascii", newline="\r\n") as cf:
        cf.write(f'FILE "{out_base}.bin" BINARY\n')
        cf.write("  TRACK 01 MODE2/2352\n")
        cf.write("    INDEX 01 00:00:00\n")

    print(f"Built {out_bin} and {out_cue} successfully!")


if __name__ == "__main__":
    main()
