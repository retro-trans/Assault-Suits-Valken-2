#!/usr/bin/env python3
"""Translate the 4 Japanese 4-bpp UI TIM textures in DATA.BIN using the game's own VWF pixel font."""

import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dump_tims import decode_tim
from taz_archive import parse_taz, SECTOR_SIZE
from vwf_patch import ASCII_FONT_ADDR, BASE_ADDR, EXE_HEADER, left_align_and_measure_font

DISC_DIR = "work/source/disc"
OUT_DIR = "work/ui/patched_tims"


def load_game_vwf_font():
    raw = open(os.path.join(DISC_DIR, "SLPS_008.54"), "rb").read()
    body = bytearray(raw[EXE_HEADER:])
    _, widths = left_align_and_measure_font(body)
    font_off = ASCII_FONT_ADDR - BASE_ADDR
    glyphs = {}
    for idx in range(94):
        ch = chr(0x21 + idx)
        rows = list(body[font_off + idx * 11 : font_off + (idx + 1) * 11])
        glyphs[ch] = (widths[ch], rows)
    return glyphs


def text_width(text: str, glyphs: dict, space_w: int = 3) -> int:
    w = 0
    for ch in text:
        if ch == " ":
            w += space_w
        elif ch in glyphs:
            w += glyphs[ch][0]
        else:
            w += 5
    return w


def draw_text_4bpp(grid, text, x0, y0, fg_idx, glyphs, shadow_idx=None, outline_idx=None, space_w=3):
    h = len(grid)
    w = len(grid[0])
    cx = x0
    for ch in text:
        if ch == " ":
            cx += space_w
            continue
        if ch not in glyphs:
            cx += 5
            continue
        gw, rows = glyphs[ch]
        for r_i, bits in enumerate(rows):
            py = y0 + r_i
            if not (0 <= py < h):
                continue
            for col in range(8):
                if bits & (0x80 >> col):
                    px = cx + col
                    if 0 <= px < w:
                        if outline_idx is not None:
                            for dy in (-1, 0, 1):
                                for dx in (-1, 0, 1):
                                    ny, nx = py + dy, px + dx
                                    if 0 <= ny < h and 0 <= nx < w and grid[ny][nx] != fg_idx:
                                        grid[ny][nx] = outline_idx
                        elif shadow_idx is not None:
                            if py + 1 < h and px + 1 < w and grid[py + 1][px + 1] != fg_idx:
                                grid[py + 1][px + 1] = shadow_idx
                        grid[py][px] = fg_idx
        cx += gw


def unpack_4bpp_tim(raw: bytes):
    clut_bnum = struct.unpack_from("<I", raw, 8)[0]
    img_off = 8 + clut_bnum
    ix, iy, iw, ih = struct.unpack_from("<4H", raw, img_off + 4)
    w = iw * 4
    px = raw[img_off + 12 :]
    grid = []
    for y in range(ih):
        row = []
        for x in range(0, w, 2):
            b = px[y * iw * 2 + (x >> 1)]
            row.append(b & 0xF)
            row.append(b >> 4)
        grid.append(row)
    return raw[: img_off + 12], iw, ih, grid


def pack_4bpp_tim(header: bytes, iw: int, ih: int, grid) -> bytes:
    out = bytearray(header)
    w = iw * 4
    for y in range(ih):
        row = grid[y]
        for x in range(0, w, 2):
            out.append((row[x] & 0xF) | ((row[x + 1] & 0xF) << 4))
    return bytes(out)


def draw_centered_bar(grid, y_start, y_end, lines, glyphs, tmpl_12, tmpl_24):
    bar_h = y_end - y_start
    tmpl = tmpl_12 if bar_h <= 12 else tmpl_24
    for dy in range(bar_h):
        grid[y_start + dy] = list(tmpl[dy])
    if len(lines) == 1:
        tw = text_width(lines[0], glyphs)
        x0 = max(24, (256 - tw) // 2)
        y0 = y_start + max(0, (bar_h - 11) // 2)
        draw_text_4bpp(grid, lines[0], x0, y0, fg_idx=0, glyphs=glyphs)
    else:
        for i, line in enumerate(lines):
            tw = text_width(line, glyphs)
            x0 = max(24, (256 - tw) // 2)
            y0 = y_start + i * 12
            draw_text_4bpp(grid, line, x0, y0, fg_idx=0, glyphs=glyphs)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    glyphs = load_game_vwf_font()
    _, entries = parse_taz(os.path.join(DISC_DIR, "DATA.TAZ"))
    bf = open(os.path.join(DISC_DIR, "DATA.BIN"), "rb")

    def read_data(idx):
        e = entries[idx]
        bf.seek(e["sector"] * SECTOR_SIZE)
        return bf.read(e["size"])

    # Extract pristine blank bar templates from DATA_0569 (y=36..47 and y=156..179)
    _, _, _, g569_ref = unpack_4bpp_tim(read_data(569))
    tmpl_12 = [list(g569_ref[y]) for y in range(36, 48)]
    tmpl_24 = [list(g569_ref[y]) for y in range(156, 180)]

    # 1. DATA_0211 (256x36): 3 single-line bars
    hdr, iw, ih, g = unpack_4bpp_tim(read_data(211))
    draw_centered_bar(g, 0, 11, ["Save complete."], glyphs, tmpl_12, tmpl_24)
    draw_centered_bar(g, 12, 23, ["Load complete."], glyphs, tmpl_12, tmpl_24)
    draw_centered_bar(g, 24, 35, ["No save data found."], glyphs, tmpl_12, tmpl_24)
    tim_211 = pack_4bpp_tim(hdr, iw, ih, g)

    # 2. DATA_0569 (256x256): Load Memory Card dialogs
    hdr, iw, ih, g = unpack_4bpp_tim(read_data(569))
    bars_569 = [
        (0, 11, ["Checking Memory Card..."]),
        (12, 23, ["Select data to load."]),
        (24, 35, ["Preparing to load data..."]),
        (48, 71, ["Insert a Memory Card", "into Memory Card slot 1."]),
        (72, 95, ["Memory Card in slot 1", "is not formatted."]),
        (96, 107, ["Format Memory Card?"]),
        (108, 131, ["Formatting...", "Do not remove Memory Card."]),
        (132, 143, ["Failed to format Memory Card."]),
        (144, 155, ["Load this data?"]),
        (216, 239, ["Loading data...", "Do not remove Memory Card."]),
        (240, 251, ["Failed to load data."]),
    ]
    for y0, y1, lines in bars_569:
        draw_centered_bar(g, y0, y1, lines, glyphs, tmpl_12, tmpl_24)
    tim_569 = pack_4bpp_tim(hdr, iw, ih, g)

    # 3. DATA_0821 (256x256): Save Memory Card dialogs
    hdr, iw, ih, g = unpack_4bpp_tim(read_data(821))
    bars_821 = [
        (0, 11, ["Checking Memory Card..."]),
        (12, 23, ["Select a slot to save."]),
        (24, 47, ["Preparing to save data...", "1 free block is required."]),
        (48, 71, ["Insert a Memory Card", "into Memory Card slot 1."]),
        (72, 95, ["Memory Card in slot 1", "is not formatted."]),
        (96, 107, ["Format Memory Card?"]),
        (108, 131, ["Formatting...", "Do not remove Memory Card."]),
        (132, 143, ["Failed to format Memory Card."]),
        (144, 155, ["Overwrite existing data?"]),
        (156, 179, ["Not enough free space", "to save data."]),
        (180, 203, ["At least 1 free block", "is required to save."]),
        (204, 215, ["Save to this slot?"]),
        (216, 239, ["Saving data...", "Do not remove Memory Card."]),
        (240, 251, ["Failed to save data."]),
    ]
    for y0, y1, lines in bars_821:
        draw_centered_bar(g, y0, y1, lines, glyphs, tmpl_12, tmpl_24)
    tim_821 = pack_4bpp_tim(hdr, iw, ih, g)

    # 4. DATA_0839 (256x160): Equipment Compatibility Legend
    hdr, iw, ih, g = unpack_4bpp_tim(read_data(839))
    # Clear ONLY the 4 Japanese text areas (keep colored squares at x=16..23, y=33..39 / x=96..103, y=33..39 / x=16..23, y=49..55)
    for y in range(6, 26):
        for x in range(4, 252):
            g[y][x] = 14
    for y in range(28, 44):
        for x in range(26, 94):
            g[y][x] = 14
        for x in range(106, 252):
            g[y][x] = 14
    for y in range(44, 62):
        for x in range(26, 252):
            g[y][x] = 14
    draw_text_4bpp(g, "[ Weapon List for Current Unit & Type ]", 16, 11, fg_idx=12, outline_idx=13, glyphs=glyphs)
    draw_text_4bpp(g, "Equippable", 28, 31, fg_idx=12, outline_idx=13, glyphs=glyphs)
    draw_text_4bpp(g, "Not Equippable", 108, 31, fg_idx=12, outline_idx=13, glyphs=glyphs)
    draw_text_4bpp(g, "Equippable via Setup Program", 28, 47, fg_idx=12, outline_idx=13, glyphs=glyphs)
    tim_839 = pack_4bpp_tim(hdr, iw, ih, g)

    for idx, data in [(211, tim_211), (569, tim_569), (821, tim_821), (839, tim_839)]:
        assert len(data) == entries[idx]["size"], f"Size mismatch on DATA_{idx:04d}"
        out_tim = os.path.join(OUT_DIR, f"DATA_{idx:04d}.tim")
        open(out_tim, "wb").write(data)
        info = decode_tim(data)
        info["image"].save(os.path.join(OUT_DIR, f"DATA_{idx:04d}.png"))
        print(f"Patched DATA_{idx:04d}.tim ({len(data)} B, exact size match!)")

    bf.close()


if __name__ == "__main__":
    main()
