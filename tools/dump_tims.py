#!/usr/bin/env python3
"""Decode all raw and LZSS-compressed PS1 TIM textures in DATA.BIN to PNGs for inspection."""

import json
import os
import struct
import sys
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from taz_archive import lzss_decompress, parse_taz, SECTOR_SIZE

DISC_DIR = "work/source/disc"
OUT_DIR = "work/source/tims"


def psx16_to_rgba(val: int):
    r = (val & 0x1F) << 3
    g = ((val >> 5) & 0x1F) << 3
    b = ((val >> 10) & 0x1F) << 3
    stp = (val >> 15) & 1
    if val == 0:
        a = 0
    else:
        a = 255
    return (r, g, b, a)


def decode_tim(data: bytes):
    if len(data) < 20 or data[:4] != b"\x10\x00\x00\x00":
        return None
    flags = struct.unpack_from("<I", data, 4)[0]
    bpp_code = flags & 7
    has_clut = bool(flags & 8)
    pos = 8
    cluts = []
    if has_clut:
        clut_bnum = struct.unpack_from("<I", data, pos)[0]
        cx, cy, cw, ch = struct.unpack_from("<4H", data, pos + 4)
        clut_data = data[pos + 12 : pos + clut_bnum]
        for row in range(ch):
            pal = []
            for col in range(cw):
                off = (row * cw + col) * 2
                if off + 2 <= len(clut_data):
                    pal.append(psx16_to_rgba(struct.unpack_from("<H", clut_data, off)[0]))
                else:
                    pal.append((0, 0, 0, 0))
            cluts.append(pal)
        pos += clut_bnum

    if pos + 12 > len(data):
        return None
    img_bnum = struct.unpack_from("<I", data, pos)[0]
    ix, iy, iw, ih = struct.unpack_from("<4H", data, pos + 4)
    px_data = data[pos + 12 : pos + img_bnum]

    if bpp_code == 0:  # 4-bpp
        width = iw * 4
        height = ih
        if width == 0 or height == 0:
            return None
        pal = cluts[0] if cluts else [(i * 17, i * 17, i * 17, 255) for i in range(16)]
        img = Image.new("RGBA", (width, height))
        pixels = img.load()
        for y in range(height):
            row_off = y * iw * 2
            for x in range(0, width, 2):
                b_off = row_off + (x >> 1)
                if b_off >= len(px_data):
                    break
                byte = px_data[b_off]
                pixels[x, y] = pal[byte & 0x0F] if (byte & 0x0F) < len(pal) else (0, 0, 0, 0)
                if x + 1 < width:
                    pixels[x + 1, y] = pal[byte >> 4] if (byte >> 4) < len(pal) else (0, 0, 0, 0)
    elif bpp_code == 1:  # 8-bpp
        width = iw * 2
        height = ih
        if width == 0 or height == 0:
            return None
        pal = cluts[0] if cluts else [(i, i, i, 255) for i in range(256)]
        img = Image.new("RGBA", (width, height))
        pixels = img.load()
        for y in range(height):
            row_off = y * iw * 2
            for x in range(width):
                b_off = row_off + x
                if b_off >= len(px_data):
                    break
                idx = px_data[b_off]
                pixels[x, y] = pal[idx] if idx < len(pal) else (0, 0, 0, 0)
    elif bpp_code == 2:  # 16-bpp
        width = iw
        height = ih
        if width == 0 or height == 0:
            return None
        img = Image.new("RGBA", (width, height))
        pixels = img.load()
        for y in range(height):
            row_off = y * iw * 2
            for x in range(width):
                b_off = row_off + x * 2
                if b_off + 2 > len(px_data):
                    break
                pixels[x, y] = psx16_to_rgba(struct.unpack_from("<H", px_data, b_off)[0])
    else:
        return None

    return {
        "image": img,
        "bpp": {0: 4, 1: 8, 2: 16}.get(bpp_code, -1),
        "width": width,
        "height": height,
        "vram": (ix, iy),
        "clut_count": len(cluts),
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    _, entries = parse_taz(os.path.join(DISC_DIR, "DATA.TAZ"))
    bf = open(os.path.join(DISC_DIR, "DATA.BIN"), "rb")

    manifest = []
    for e in entries:
        bf.seek(e["sector"] * SECTOR_SIZE)
        d = bf.read(e["size"])
        is_lz = False
        raw_tim = None
        if len(d) >= 4 and d[:4] == b"\x10\x00\x00\x00":
            raw_tim = d
        elif len(d) >= 8 and (d[4] & 1) and d[5] == 0x10:
            usz = struct.unpack_from("<I", d, 0)[0]
            if len(d) < usz <= 1024 * 1024:
                dec = lzss_decompress(d)
                if len(dec) == usz and dec[:4] == b"\x10\x00\x00\x00":
                    raw_tim = dec
                    is_lz = True
        if raw_tim is None:
            continue
        info = decode_tim(raw_tim)
        if info is None:
            continue
        png_name = f"DATA_{e['index']:04d}.png"
        info["image"].save(os.path.join(OUT_DIR, png_name))
        manifest.append(
            {
                "index": e["index"],
                "png": png_name,
                "lzss": is_lz,
                "bpp": info["bpp"],
                "width": info["width"],
                "height": info["height"],
                "vram": info["vram"],
                "clut_count": info["clut_count"],
                "orig_size": e["size"],
                "raw_size": len(raw_tim),
            }
        )

    bf.close()
    with open(os.path.join(OUT_DIR, "_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"Decoded {len(manifest)} TIM textures from DATA.BIN into {OUT_DIR}")


if __name__ == "__main__":
    main()
