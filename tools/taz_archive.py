#!/usr/bin/env python3
"""TAZ/BIN archive extractor and repacker for Assault Suits Valken 2."""

import argparse
import json
import os
import struct

SECTOR_SIZE = 2048
HASH_TABLE_END = 0x4100


def lzss_decompress(data: bytes) -> bytes:
    if len(data) < 4:
        return b""
    out_size = struct.unpack_from("<I", data, 0)[0]
    ring = bytearray(0x1000)
    r = 0xFEE
    src = 4
    out = bytearray()
    flags = 0
    n = len(data)
    while len(out) < out_size and src < n:
        flags >>= 1
        if not (flags & 0x100):
            flags = data[src] | 0xFF00
            src += 1
        if flags & 1:
            if src >= n:
                break
            b = data[src]
            src += 1
            out.append(b)
            ring[r] = b
            r = (r + 1) & 0xFFF
        else:
            if src + 1 >= n:
                break
            b0 = data[src]
            b1 = data[src + 1]
            src += 2
            pos = b0 | ((b1 & 0xF0) << 4)
            length = (b1 & 0x0F) + 3
            for k in range(length):
                b = ring[(pos + k) & 0xFFF]
                out.append(b)
                ring[r] = b
                r = (r + 1) & 0xFFF
                if len(out) >= out_size:
                    break
    return bytes(out)


def lzss_compress(data: bytes) -> bytes:
    """Fast hash-chain Haruhiko Okumura LZSS compressor matching 0x80017120."""
    n = len(data)
    out = bytearray(struct.pack("<I", n))
    ring = bytearray(0x1000)
    r = 0xFEE
    # Simple 3-byte hash -> list of ring positions (kept small for speed)
    # To be 100% faithful to ring buffer contents, track ring bytes directly.
    # For small tables or scripts, a clean sliding-window search works great.
    # Let's use a 3-byte dict mapping (b0,b1,b2) -> recent virtual offsets.
    # Virtual offset `pos` lives at ring index `(0xFEE + pos) & 0xFFF`.
    heads = {}
    i = 0
    while i < n:
        flag_pos = len(out)
        out.append(0)
        flags = 0
        for bit in range(8):
            if i >= n:
                break
            best_len = 0
            best_ring_pos = 0
            if i + 3 <= n:
                key = (data[i], data[i + 1], data[i + 2])
                candidates = heads.get(key)
                if candidates:
                    # Only consider positions within last 4095 bytes (so not overwritten in ring)
                    min_vpos = max(0, i - 4095)
                    for vpos in reversed(candidates):
                        if vpos < min_vpos:
                            break
                        # Also cannot overlap current write cursor in a way that reads stale future?
                        # Actually LZSS allows overlapping (RLE-like) as long as vpos < i!
                        max_l = min(18, n - i)
                        l = 3
                        while l < max_l and data[vpos + l] == data[i + l]:
                            l += 1
                        if l > best_len:
                            best_len = l
                            best_ring_pos = (0xFEE + vpos) & 0xFFF
                            if l == 18:
                                break
            if best_len >= 3:
                b0 = best_ring_pos & 0xFF
                b1 = ((best_ring_pos >> 4) & 0xF0) | (best_len - 3)
                out.append(b0)
                out.append(b1)
                for k in range(best_len):
                    if i + k + 3 <= n:
                        k3 = (data[i + k], data[i + k + 1], data[i + k + 2])
                        lst = heads.setdefault(k3, [])
                        lst.append(i + k)
                        if len(lst) > 32:
                            del lst[:-16]
                    ring[r] = data[i + k]
                    r = (r + 1) & 0xFFF
                i += best_len
            else:
                flags |= 1 << bit
                out.append(data[i])
                if i + 3 <= n:
                    k3 = (data[i], data[i + 1], data[i + 2])
                    lst = heads.setdefault(k3, [])
                    lst.append(i)
                    if len(lst) > 32:
                        del lst[:-16]
                ring[r] = data[i]
                r = (r + 1) & 0xFFF
                i += 1
        out[flag_pos] = flags
    return bytes(out)


def parse_taz(taz_path: str):
    raw = open(taz_path, "rb").read()
    dec = lzss_decompress(raw)
    assert len(dec) >= HASH_TABLE_END
    count = (len(dec) - HASH_TABLE_END) // 8
    entries = []
    for idx in range(count):
        sector, size = struct.unpack_from("<II", dec, HASH_TABLE_END + idx * 8)
        entries.append({"index": idx, "sector": sector, "size": size})
    return dec, entries


def extract_archive(name: str, disc_dir: str, out_dir: str):
    taz_path = os.path.join(disc_dir, f"{name}.TAZ")
    bin_path = os.path.join(disc_dir, f"{name}.BIN")
    dec, entries = parse_taz(taz_path)
    arch_dir = os.path.join(out_dir, name)
    os.makedirs(arch_dir, exist_ok=True)

    with open(bin_path, "rb") as bf:
        for e in entries:
            bf.seek(e["sector"] * SECTOR_SIZE)
            data = bf.read(e["size"])
            out_path = os.path.join(arch_dir, f"{e['index']:04d}.bin")
            with open(out_path, "wb") as of:
                of.write(data)

    meta_path = os.path.join(arch_dir, "_index.json")
    with open(meta_path, "w", encoding="utf-8") as mf:
        json.dump({"archive": name, "count": len(entries), "entries": entries}, mf, indent=2)
    return len(entries)


def main():
    ap = argparse.ArgumentParser(description="Extract TAZ/BIN archives")
    ap.add_argument("--disc-dir", default="work/source/disc")
    ap.add_argument("--out-dir", default="work/source/archives")
    args = ap.parse_args()

    total = 0
    for name in ["CMT", "DATA", "ELS", "PRM", "WPN"]:
        c = extract_archive(name, args.disc_dir, args.out_dir)
        print(f"{name}: extracted {c} files")
        total += c
    print(f"Total extracted: {total} files")


if __name__ == "__main__":
    main()
