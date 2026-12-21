#!/usr/bin/env python3
"""Dual-resolution GPUSTAT-aware VWF patcher for Assault Suits Valken 2 (SLPS_008.54).

Reads PS1 GPUSTAT (0x1F801814) bit 18 (0x00040000) at runtime:
  - 320x240 mode (bit 18 == 0: Title, Warning, Ship, Menus):
      Uses exact 1:1 native Fusion Pixel 12px (16x12 1-bpp at 0x80086800,
      width table at 0x80087900). Zero fractional resampling, razor-sharp 1:1 pixels.
  - 512x240 / 640x240 mode (bit 18 == 1: Battle):
      Uses wide 1.45x aspect-compensated Fusion Pixel 10px (16x12 1-bpp at 0x80085E00,
      width table at 0x80087880), so battle text has natural 1:1 visual proportions.

Also clamps inter-character kerning at 0x80039614 to max(1, spacing >> 1) so
spacing==0 windows (upper WARNING box) match dialogue & lower WARNING kerning.
"""

import json
import os
import struct
from PIL import Image, ImageDraw, ImageFont

EXE_HEADER = 0x800
BASE_ADDR = 0x80010000
ASCII_FONT_ADDR = 0x80074240

# Unused tail of static JIS Level-1 kanji .rodata (0x80077B30..0x80087A00)
FONT_BATTLE_ADDR = 0x80085E00   # 94 * 24 = 2,256 bytes (0x80085E00..0x800866D0)
FONT_SHIP_ADDR = 0x80086800     # 94 * 24 = 2,256 bytes (0x80086800..0x800870D0)
VWF_TBL_BATTLE = 0x80087880     # 96 bytes (512x240 Battle widths)
VWF_TBL_SHIP = 0x80087900       # 96 bytes (320x240 Ship/Title/Menu widths)
HOOK_WIDTH_ADDR = 0x80087960    # 16 instructions (0x80087960..0x800879A0)
HOOK_SPRITE_ADDR = 0x800879A0   # 16 instructions (0x800879A0..0x800879E0)
HOOK_WORDWRAP = 0x80087640      # 48 instructions (0x80087640..0x80087700)
HOOK_NEWLINE = 0x80087710       # 17 instructions (0x80087710..0x80087754)
HOOK_CACHE_KEY = 0x80087760     # 13 instructions (0x80087760..0x80087794)
HOOK_CACHE_STORE = 0x800877A0   # 13 instructions (0x800877A0..0x800877D4)
HOOK_RAST_ADDR = 0x800877E0     # 16 instructions (0x800877E0..0x80087820)

FUSION_12_TTF = "work/ui/fonts/fusion-pixel/fusion-pixel-12px-proportional-latin.ttf"
FUSION_10_TTF = "work/ui/fonts/fusion-pixel/fusion-pixel-10px-proportional-latin.ttf"


def mips_j(target):
    return (2 << 26) | ((target >> 2) & 0x03FFFFFF)

def mips_beq(rs, rt, offset_insns):
    return (4 << 26) | (rs << 21) | (rt << 16) | (offset_insns & 0xFFFF)

def mips_bne(rs, rt, offset_insns):
    return (5 << 26) | (rs << 21) | (rt << 16) | (offset_insns & 0xFFFF)

def mips_addiu(rt, rs, imm):
    return (9 << 26) | (rs << 21) | (rt << 16) | (imm & 0xFFFF)

def mips_sltiu(rt, rs, imm):
    return (11 << 26) | (rs << 21) | (rt << 16) | (imm & 0xFFFF)

def mips_andi(rt, rs, imm):
    return (12 << 26) | (rs << 21) | (rt << 16) | (imm & 0xFFFF)

def mips_ori(rt, rs, imm):
    return (13 << 26) | (rs << 21) | (rt << 16) | (imm & 0xFFFF)

def mips_lui(rt, imm):
    return (15 << 26) | (rt << 16) | (imm & 0xFFFF)

def mips_lh(rt, rs, imm):
    return (33 << 26) | (rs << 21) | (rt << 16) | (imm & 0xFFFF)

def mips_lw(rt, rs, imm):
    return (35 << 26) | (rs << 21) | (rt << 16) | (imm & 0xFFFF)

def mips_lbu(rt, rs, imm):
    return (36 << 26) | (rs << 21) | (rt << 16) | (imm & 0xFFFF)

def mips_lhu(rt, rs, imm):
    return (37 << 26) | (rs << 21) | (rt << 16) | (imm & 0xFFFF)

def mips_sh(rt, rs, imm):
    return (41 << 26) | (rs << 21) | (rt << 16) | (imm & 0xFFFF)

def mips_sll(rd, rt, sa):
    return (rt << 16) | (rd << 11) | ((sa & 0x1F) << 6) | 0x00

def mips_sra(rd, rt, sa):
    return (rt << 16) | (rd << 11) | ((sa & 0x1F) << 6) | 0x03

def mips_addu(rd, rs, rt):
    return (rs << 21) | (rt << 16) | (rd << 11) | 0x21

def mips_subu(rd, rs, rt):
    return (rs << 21) | (rt << 16) | (rd << 11) | 0x23

def mips_and(rd, rs, rt):
    return (rs << 21) | (rt << 16) | (rd << 11) | 0x24

def mips_slt(rd, rs, rt):
    return (rs << 21) | (rt << 16) | (rd << 11) | 0x2A

NOP = 0x00000000
ZERO, AT, V0, V1, A0, A1 = 0, 1, 2, 3, 4, 5
T0, T1, T2, T3, T4, T5, T6, T7 = 8, 9, 10, 11, 12, 13, 14, 15
S1, S3, S4, S5, S6 = 17, 19, 20, 21, 22
T8, T9 = 24, 25


def left_align_and_measure_font(body: bytearray):
    """Legacy 8x11 left-align helper (used by tools/patch_tims.py)."""
    font_off = ASCII_FONT_ADDR - BASE_ADDR
    widths = bytearray(96)
    char_widths = {}
    for idx in range(94):
        ch = chr(0x21 + idx)
        off = font_off + idx * 11
        rows = list(body[off : off + 11])
        or_all = 0
        for r in rows:
            or_all |= r
        if or_all == 0:
            w = 3
        else:
            left = 0
            while left < 8 and not (or_all & (0x80 >> left)):
                left += 1
            if left > 0:
                rows = [((r << left) & 0xFF) for r in rows]
                body[off : off + 11] = bytes(rows)
                or_all = (or_all << left) & 0xFF
            right = 0
            for col in range(8):
                if or_all & (0x80 >> col):
                    right = col + 1
            w = max(2, min(8, right + 1))
        widths[idx] = w
        char_widths[ch] = w
    widths[94] = 6
    widths[95] = 6
    char_widths[" "] = 3
    return bytes(widths), char_widths


def generate_ship_1to1_font():
    """Exact 1:1 native Fusion Pixel 12px (16x12 1-bpp, 24B/glyph) for 320x240."""
    font = ImageFont.truetype(FUSION_12_TTF, 12)
    font_data = bytearray()
    widths = bytearray(96)
    char_widths = {}

    for idx in range(94):
        ch = chr(0x21 + idx)
        canvas = Image.new("1", (20, 20), 0)
        ImageDraw.Draw(canvas).text((2, 2), ch, fill=1, font=font)
        grid = [[1 if canvas.getpixel((x, 5 + y)) else 0 for x in range(20)] for y in range(12)]
        xs = [x for y in range(12) for x in range(20) if grid[y][x]]
        if not xs:
            font_data.extend(b"\x00" * 24)
            widths[idx] = 4
            char_widths[ch] = 4
            continue
        min_x, max_x = min(xs), max(xs)
        ink_w = min(15, max_x - min_x + 1)
        for y in range(12):
            b0 = b1 = 0
            for dx in range(ink_w):
                if grid[y][min_x + dx]:
                    if dx < 8:
                        b0 |= 0x80 >> dx
                    else:
                        b1 |= 0x80 >> (dx - 8)
            font_data.append(b0)
            font_data.append(b1)
        adv = max(2, min(15, ink_w))
        widths[idx] = adv
        char_widths[ch] = adv

    widths[94] = widths[95] = 6
    char_widths[" "] = 3
    return bytes(font_data), bytes(widths), char_widths


def generate_battle_wide_font():
    """Exact 2x horizontal integer-doubled Fusion Pixel 12px (16x12 1-bpp, 24B/glyph) for 512x240 Battle.

    Uses pure integer 2x pixel doubling of the exact same 12px Hangar/Ship font
    (zero bilinear resampling, zero uneven stems, exact same 12px height as Hangar).
    Only 'W' (9px native) is trimmed cleanly on 3 interior columns to fit 15px.
    """
    font = ImageFont.truetype(FUSION_12_TTF, 12)
    font_data = bytearray()
    widths = bytearray(96)
    char_widths = {}

    for idx in range(94):
        ch = chr(0x21 + idx)
        canvas = Image.new("1", (20, 20), 0)
        ImageDraw.Draw(canvas).text((2, 2), ch, fill=1, font=font)
        grid = [[1 if canvas.getpixel((x, 5 + y)) else 0 for x in range(20)] for y in range(12)]
        xs = [x for y in range(12) for x in range(20) if grid[y][x]]
        if not xs:
            font_data.extend(b"\x00" * 24)
            widths[idx] = 6
            char_widths[ch] = 6
            continue
        min_x, max_x = min(xs), max(xs)
        orig_w = max_x - min_x + 1
        if orig_w * 2 <= 15:
            dup = [2] * orig_w
        else:
            # Only 'W' (9px): drop 3 symmetric interior columns -> 15px
            dup = [2] * orig_w
            for c_idx in (2, 4, 6):
                if c_idx < orig_w:
                    dup[c_idx] = 1
        out_w = min(15, sum(dup))
        for y in range(12):
            row_bits = []
            for dx in range(orig_w):
                bit = grid[y][min_x + dx]
                row_bits.extend([bit] * dup[dx])
            b0 = b1 = 0
            for dx in range(out_w):
                if row_bits[dx]:
                    if dx < 8:
                        b0 |= 0x80 >> dx
                    else:
                        b1 |= 0x80 >> (dx - 8)
            font_data.append(b0)
            font_data.append(b1)
        adv = max(2, min(15, out_w))
        widths[idx] = adv
        char_widths[ch] = adv

    widths[94] = widths[95] = 8
    char_widths[" "] = 3
    return bytes(font_data), bytes(widths), char_widths


def apply_vwf_patch(exe_bytes: bytes):
    """Apply dual-resolution GPUSTAT-aware VWF patch to SLPS_008.54 bytes."""
    buf = bytearray(exe_bytes)
    body = bytearray(buf[EXE_HEADER:])

    font_ship, w_ship_b, w_ship = generate_ship_1to1_font()
    font_battle, w_battle_b, w_battle = generate_battle_wide_font()

    # 1. Write both 16x12 fonts and both 96-byte width tables
    body[FONT_BATTLE_ADDR - BASE_ADDR : FONT_BATTLE_ADDR - BASE_ADDR + len(font_battle)] = font_battle
    body[FONT_SHIP_ADDR - BASE_ADDR : FONT_SHIP_ADDR - BASE_ADDR + len(font_ship)] = font_ship
    body[VWF_TBL_BATTLE - BASE_ADDR : VWF_TBL_BATTLE - BASE_ADDR + 96] = w_battle_b
    body[VWF_TBL_SHIP - BASE_ADDR : VWF_TBL_SHIP - BASE_ADDR + 96] = w_ship_b

    # 2. Verify original patch sites
    p_alloc = 0x80015750 - BASE_ADDR
    assert struct.unpack_from("<I", body, p_alloc)[0] == 0x24040008
    p1 = 0x80015560 - BASE_ADDR
    assert struct.unpack_from("<4I", body, p1) == (0x14400009, 0x24030006, 0x08005562, 0x2403000C)
    p2 = 0x800157BC - BASE_ADDR
    assert struct.unpack_from("<2I", body, p2) == (0x080055F2, 0x24020006)
    p_space = 0x80039508 - BASE_ADDR
    assert struct.unpack_from("<I", body, p_space)[0] == 0x24630002
    p_rast = 0x8004018C - BASE_ADDR
    assert struct.unpack_from("<I", body, p_rast)[0] == 0x31A3FFFF
    p_rows = 0x80040174 - BASE_ADDR
    assert struct.unpack_from("<I", body, p_rows)[0] == 0x2882000B
    p_kern = 0x80039614 - BASE_ADDR
    assert struct.unpack_from("<4I", body, p_kern) == (0x00031C00, 0x00032403, 0x00031FC2, 0x00832021)

    # 3. Allocate 16x12 4-bpp VRAM tile for ASCII (0x80015750)
    struct.pack_into("<I", body, p_alloc, mips_addiu(A0, ZERO, 16))

    # 4. Patch 0x80040174 to render all 12 rows (no 12th-row clear) and redirect 0x8004018C -> HOOK_RAST_ADDR
    struct.pack_into("<I", body, p_rows, 0x2882000C)
    struct.pack_into("<I", body, 0x80040180 - BASE_ADDR, NOP)
    struct.pack_into("<I", body, 0x80040188 - BASE_ADDR, NOP)
    struct.pack_into("<2I", body, p_rast, mips_j(HOOK_RAST_ADDR), mips_andi(V1, T5, 0xFFFF))

    # HOOK_RAST_ADDR (0x800877E0): select FONT_SHIP (320x240) or FONT_BATTLE (512x240) via GPUSTAT bit 18!
    #   +0x00: sll   $v0, $v1, 1         (idx * 2)
    #   +0x04: addu  $v0, $v0, $v1       (idx * 3)
    #   +0x08: sll   $v0, $v0, 3         (idx * 24)
    #   +0x0C: lui   $v1, 0x1F80
    #   +0x10: lw    $v1, 0x1814($v1)    (GPUSTAT)
    #   +0x14: lui   $at, 0x0004         (bit 18 = 512/640px mode)
    #   +0x18: and   $v1, $v1, $at
    #   +0x1C: beq   $v1, $zero, +2      (-> +0x28: ship font)
    #   +0x20: lui   $v1, 0x8008         (delay slot)
    #   +0x24: j     +0x30 (0x80087810)  (battle font!)
    #   +0x28: addiu $v1, $v1, 0x5E00    (delay slot: FONT_BATTLE_ADDR)
    #   +0x2C: addiu $v1, $v1, 0x6800    (ship font: FONT_SHIP_ADDR)
    #   +0x30: addu  $v1, $v1, $v0
    #   +0x34: lui   $t6, 0x8008
    #   +0x38: j     0x8004011C
    #   +0x3C: addiu $t6, $t6, 0x7A30
    hook_rast = [
        mips_sll(V0, V1, 1),
        mips_addu(V0, V0, V1),
        mips_sll(V0, V0, 3),
        mips_lui(V1, 0x1F80),
        mips_lw(V1, V1, 0x1814),
        mips_lui(AT, 0x0004),
        mips_and(V1, V1, AT),
        mips_beq(V1, ZERO, 3),            # branch to +0x2C (FONT_SHIP_ADDR)
        mips_lui(V1, 0x8008),
        mips_j(HOOK_RAST_ADDR + 0x30),
        mips_addiu(V1, V1, 0x5E00),       # FONT_BATTLE_ADDR
        mips_addiu(V1, V1, 0x6800),       # FONT_SHIP_ADDR
        mips_addu(V1, V1, V0),
        mips_lui(T6, 0x8008),
        mips_j(0x8004011C),
        mips_addiu(T6, T6, 0x7A30),
    ]
    struct.pack_into(f"<{len(hook_rast)}I", body, HOOK_RAST_ADDR - BASE_ADDR, *hook_rast)

    # 5. Patch get_glyph_width (0x80015560) -> HOOK_WIDTH_ADDR (0x80087960)
    struct.pack_into(
        "<4I",
        body,
        p1,
        mips_beq(V0, ZERO, 9),
        mips_addiu(V1, ZERO, 12),
        mips_j(HOOK_WIDTH_ADDR),
        NOP,
    )
    hook1 = [
        mips_sltiu(V0, A0, 94),
        mips_beq(V0, ZERO, 12),           # -> fallback j 0x80015588
        mips_addiu(V1, ZERO, 6),
        mips_lui(V0, 0x1F80),
        mips_lw(V0, V0, 0x1814),
        mips_lui(AT, 0x0004),
        mips_and(V0, V0, AT),
        mips_beq(V0, ZERO, 3),            # -> ship table
        mips_lui(V0, 0x8008),
        mips_j(HOOK_WIDTH_ADDR + 0x30),
        mips_addiu(V0, V0, 0x7880),       # VWF_TBL_BATTLE
        mips_addiu(V0, V0, 0x7900),       # VWF_TBL_SHIP
        mips_addu(V0, V0, A0),
        mips_lbu(V1, V0, 0),
        mips_j(0x80015588),
        NOP,
    ]
    struct.pack_into(f"<{len(hook1)}I", body, HOOK_WIDTH_ADDR - BASE_ADDR, *hook1)

    # 6. Patch build_glyph_sprite (0x800157BC) -> HOOK_SPRITE_ADDR (0x800879A0)
    struct.pack_into("<2I", body, p2, mips_j(HOOK_SPRITE_ADDR), mips_addiu(V1, S4, -0x21))
    hook2 = [
        mips_sltiu(V0, V1, 94),
        mips_beq(V0, ZERO, 12),           # -> fallback j 0x800157C8
        mips_addiu(V0, ZERO, 6),
        mips_lui(V0, 0x1F80),
        mips_lw(V0, V0, 0x1814),
        mips_lui(AT, 0x0004),
        mips_and(V0, V0, AT),
        mips_beq(V0, ZERO, 3),            # -> ship table
        mips_lui(V0, 0x8008),
        mips_j(HOOK_SPRITE_ADDR + 0x30),
        mips_addiu(V0, V0, 0x7880),       # VWF_TBL_BATTLE
        mips_addiu(V0, V0, 0x7900),       # VWF_TBL_SHIP
        mips_addu(V0, V0, V1),
        mips_lbu(V0, V0, 0),
        mips_j(0x800157C8),
        NOP,
    ]
    struct.pack_into(f"<{len(hook2)}I", body, HOOK_SPRITE_ADDR - BASE_ADDR, *hook2)

    # 7. Space (' ') for style 0 at 0x80039508: addiu $v1, $v1, 3 (+1px = 4px)
    struct.pack_into("<I", body, p_space, mips_addiu(V1, V1, 3))

    # 8. Clamp inter-character kerning at 0x80039614 to max(1, spacing >> 1)
    struct.pack_into(
        "<4I",
        body,
        p_kern,
        mips_sra(A0, V1, 1),
        mips_sltiu(V1, A0, 1),
        mips_addu(A0, A0, V1),
        NOP,
    )
    struct.pack_into("<I", body, 0x8003962C - BASE_ADDR, NOP)

    # 9. Separate 320x240 Ship and 512x240 Battle entries in the 128-slot VRAM glyph cache
    #    by ORing 0x0080 into the cache key for ASCII ($s5 != 0) when GPUSTAT bit 18 == 1!
    p_ckey = 0x800156E4 - BASE_ADDR
    assert struct.unpack_from("<3I", body, p_ckey) == (0x3296FFFF, 0x0C005567, 0x02C02021)
    # $ra is already saved on stack at 0x44($sp) in 0x8001567C, so calling jal 0x8001559c
    # inside HOOK_CACHE_KEY and then jumping to 0x800156F0 is 100% safe.
    struct.pack_into("<3I", body, p_ckey, mips_j(HOOK_CACHE_KEY), mips_andi(S6, S4, 0xFFFF), NOP)
    hook_ckey = [
        mips_beq(S5, ZERO, 8),          # if Kanji ($s5 == 0), skip battle tag -> [9] jal 0x8001559c
        mips_addu(A0, S6, ZERO),        # delay slot: $a0 = $s6
        mips_lui(V0, 0x1F80),
        mips_lw(V0, V0, 0x1814),
        mips_lui(AT, 0x0004),
        mips_and(V0, V0, AT),
        mips_beq(V0, ZERO, 2),          # if 320px mode, keep $a0 = $s6 -> [9] jal 0x8001559c
        NOP,
        mips_ori(A0, S6, 0x0080),       # 512px Battle ASCII -> key |= 0x0080
        0x0C005567,                     # [9] jal 0x8001559c (FN_CACHE_GLYPH_SLOT)
        NOP,
        mips_j(0x800156F0),
        NOP,
    ]
    struct.pack_into(f"<{len(hook_ckey)}I", body, HOOK_CACHE_KEY - BASE_ADDR, *hook_ckey)

    # Also update cache-miss store at 0x80015748 (`beqz $s5, 0x80015770; sh $s4, ($a1)`) -> HOOK_CACHE_STORE
    p_cstore = 0x80015748 - BASE_ADDR
    assert struct.unpack_from("<2I", body, p_cstore) == (0x12A00009, 0xA4B40000)
    struct.pack_into("<2I", body, p_cstore, mips_j(HOOK_CACHE_STORE), NOP)
    hook_cstore = [
        mips_beq(S5, ZERO, 10),         # if Kanji ($s5 == 0) -> [11] j 0x80015770
        mips_addu(V0, S4, ZERO),        # delay slot: $v0 = $s4
        mips_lui(V1, 0x1F80),
        mips_lw(V1, V1, 0x1814),
        mips_lui(AT, 0x0004),
        mips_and(V1, V1, AT),
        mips_beq(V1, ZERO, 2),          # if 320px mode, keep $v0 = $s4 -> [9] j 0x80015750
        NOP,
        mips_ori(V0, S4, 0x0080),       # 512px Battle ASCII -> store $s4 | 0x0080
        mips_j(0x80015750),             # [9] return to ASCII cache-miss alloc
        mips_sh(V0, A1, 0),             # delay slot: sh $v0, ($a1)
        mips_j(0x80015770),             # [11] Kanji cache-miss alloc
        mips_sh(V0, A1, 0),             # delay slot: sh $s4, ($a1)
    ]
    struct.pack_into(f"<{len(hook_cstore)}I", body, HOOK_CACHE_STORE - BASE_ADDR, *hook_cstore)

    # 10. Real-time word-wrap hook at 0x80039510 (style-0 space handler).
    #     On every ' ', peeks ahead to the next word using the active GPUSTAT width table
    #     (VWF_TBL_SHIP in 320x240, VWF_TBL_BATTLE in 512x240); if the word won't fit
    #     in box_w (0x26($s1)), swallows the space and jumps to 0x80039404 (newline).
    p_ww = 0x80039510 - BASE_ADDR
    assert struct.unpack_from("<2I", body, p_ww) == (0x0800E593, 0xA622001E)
    struct.pack_into("<2I", body, p_ww, mips_j(HOOK_WORDWRAP), NOP)

    ww_asm = [
        # Preconditions: auto_wrap (0x2f($s1) != 0) and C-string mode (4($s3) == 0)
        mips_lbu(T0, S1, 0x2F),
        mips_lbu(T1, S3, 4),
        ("beq", T0, ZERO, "no_wrap"),
        NOP,
        ("bne", T1, ZERO, "no_wrap"),
        NOP,
        # rel_x = new_x ($v0) - left_x, box_w = 0x26($s1), kern = max(1, spacing >> 1)
        mips_lh(T1, S1, 0x22),
        mips_lh(T2, S1, 0x26),
        mips_subu(T3, V0, T1),
        mips_lhu(T4, S1, 0x2A),
        NOP,
        mips_sra(T4, T4, 1),
        mips_sltiu(AT, T4, 1),
        mips_addu(T4, T4, AT),
        # Select width table via GPUSTAT bit 18
        mips_lui(T5, 0x1F80),
        mips_lw(T5, T5, 0x1814),
        mips_lui(AT, 0x0004),
        mips_and(T5, T5, AT),
        ("beq", T5, ZERO, "ship_tbl"),
        mips_lui(T5, 0x8008),
        ("j", "tbl_done"),
        mips_addiu(T5, T5, 0x7880),       # VWF_TBL_BATTLE
        ("label", "ship_tbl"),
        mips_addiu(T5, T5, 0x7900),       # VWF_TBL_SHIP
        ("label", "tbl_done"),
        # Peek ahead through next word starting at $t6 = *($s3)
        mips_lw(T6, S3, 0),
        NOP,
        ("label", "loop"),
        mips_lbu(T7, T6, 0),
        mips_addiu(T6, T6, 1),
        mips_sltiu(AT, T7, 0x21),         # <= 0x20 -> end of word
        ("bne", AT, ZERO, "check_fit"),
        NOP,
        mips_sltiu(AT, T7, 0x7F),         # >= 0x7F (e.g. SJIS '▼') -> add 12px and stop
        ("beq", AT, ZERO, "sjis_tail"),
        mips_addiu(T7, T7, -0x21),
        mips_addu(T8, T5, T7),
        mips_lbu(T9, T8, 0),
        NOP,
        mips_addu(T3, T3, T9),
        ("j", "loop"),
        mips_addu(T3, T3, T4),
        ("label", "sjis_tail"),
        mips_addiu(T3, T3, 12),
        ("label", "check_fit"),
        mips_subu(T3, T3, T4),            # exclude trailing kern of last glyph
        mips_slt(AT, T3, T2),             # rel_x_vis < box_w ?
        ("bne", AT, ZERO, "no_wrap"),
        NOP,
        mips_j(0x80039404),               # WRAP: execute newline handler (swallows space)
        NOP,
        ("label", "no_wrap"),
        mips_j(0x8003964C),               # FITS: commit new_x and continue
        mips_sh(V0, S1, 0x1E),
    ]
    labels = {}
    pc = 0
    for item in ww_asm:
        if isinstance(item, tuple) and item[0] == "label":
            labels[item[1]] = pc
        else:
            pc += 1
    hook_ww = []
    idx = 0
    for item in ww_asm:
        if isinstance(item, tuple) and item[0] == "label":
            continue
        if isinstance(item, tuple):
            op = item[0]
            if op == "beq":
                hook_ww.append(mips_beq(item[1], item[2], labels[item[3]] - idx - 1))
            elif op == "bne":
                hook_ww.append(mips_bne(item[1], item[2], labels[item[3]] - idx - 1))
            elif op == "j":
                hook_ww.append(mips_j(HOOK_WORDWRAP + labels[item[1]] * 4))
        else:
            hook_ww.append(item)
        idx += 1
    assert HOOK_WORDWRAP + len(hook_ww) * 4 <= HOOK_NEWLINE, "HOOK_WORDWRAP overflow!"
    struct.pack_into(f"<{len(hook_ww)}I", body, HOOK_WORDWRAP - BASE_ADDR, *hook_ww)

    # 11. Compact vertical line pitch ONLY for Style-0 auto-wrap dialogue in 512x240 Battle
    #     (0x8003911C) so 5 lines ([Speaker] + 4 body lines) fit inside the 63px Battle box
    #     without affecting Battle MENU / HUD windows (style != 0 or auto_wrap == 0) or 320x240 Ship.
    p_nl = 0x8003911C - BASE_ADDR
    assert struct.unpack_from("<2I", body, p_nl) == (0x00651821, 0x00431021)
    struct.pack_into("<2I", body, p_nl, mips_j(HOOK_NEWLINE), NOP)
    hook_nl = [
        mips_beq(V1, ZERO, 13),           # [0]  blank line ($v1 == 0) -> [14] keep $a1
        mips_lbu(T0, A0, 0),              # [1]  delay slot: font style 0($a0)
        mips_lbu(T1, A0, 0x2F),           # [2]  auto_wrap flag 0x2f($a0) (load delay for $t0)
        mips_bne(T0, ZERO, 10),           # [3]  style != 0 (Battle MENU/HUD!) -> [14] keep $a1
        NOP,                              # [4]
        mips_beq(T1, ZERO, 8),            # [5]  auto_wrap == 0 (non-dialogue!) -> [14] keep $a1
        NOP,                              # [6]
        mips_lui(T0, 0x1F80),             # [7]
        mips_lw(T0, T0, 0x1814),          # [8]  GPUSTAT
        mips_lui(AT, 0x0004),             # [9]  bit 18 = 512x240 Battle
        mips_and(T0, T0, AT),             # [10]
        mips_beq(T0, ZERO, 2),            # [11] 320x240 Ship -> [14] keep $a1
        NOP,                              # [12]
        mips_addiu(A1, ZERO, 0),          # [13] 512x240 Battle Style-0 dialogue -> dy = 12px
        mips_addu(V1, V1, A1),            # [14]
        mips_j(0x80039124),               # [15]
        mips_addu(V0, V0, V1),            # [16]
    ]
    assert HOOK_NEWLINE + len(hook_nl) * 4 <= HOOK_CACHE_KEY, "HOOK_NEWLINE overflow!"
    struct.pack_into(f"<{len(hook_nl)}I", body, HOOK_NEWLINE - BASE_ADDR, *hook_nl)

    # Latch Circle for this renderer invocation. Consume only its pressed
    # edge so a later script poll in the same update cannot advance too.
    SP = 29
    for addr, original, replacement in (
        (0x80039130, 0x27BDFFD0, 0x27BDFFC8),  # reserve 8 more bytes
        (0x80039198, NOP, 0xAFA00030),         # sw zero, 0x30(sp)
        (0x800396E8, 0x27BD0030, 0x27BD0038),
    ):
        assert struct.unpack_from("<I", body, addr - BASE_ADDR)[0] == original
        struct.pack_into("<I", body, addr - BASE_ADDR, replacement)
    reveal = 0x800875C0
    site = 0x800391BC - BASE_ADDR
    assert struct.unpack_from("<2I", body, site) == (
        mips_lbu(V1, S1, 0x1C), mips_lw(S4, S1, 0xC))
    struct.pack_into("<2I", body, site, mips_j(reveal), mips_lw(S4, S1, 0xC))
    hook = [
        mips_lbu(T0, S1, 0),
        mips_lbu(T1, S1, 0x2F),
        mips_bne(T0, ZERO, 16),       # [2] normal delay -> [19]
        mips_lbu(V1, S1, 0x1C),
        mips_beq(T1, ZERO, 14),
        mips_lw(T0, S6, 0x1C),
        mips_beq(V1, ZERO, 12),       # already instant
        mips_lw(T1, SP, 0x30),
        mips_bne(T0, ZERO, 10),       # suspended
        mips_lui(T0, 0x800D),
        mips_bne(T1, ZERO, 7),        # latched -> [18]
        mips_lhu(T1, T0, -0x4CE),     # P1 pressed, 0x800CFB32
        NOP,
        mips_andi(T2, T1, 0x20),
        mips_beq(T2, ZERO, 4),
        mips_andi(T1, T1, 0xFFDF),
        mips_sh(T1, T0, -0x4CE),
        mips_sh(T2, SP, 0x30),
        mips_addiu(V1, ZERO, 0),
        mips_j(0x800391C4),
        NOP,
    ]
    assert reveal + len(hook) * 4 <= HOOK_WORDWRAP
    struct.pack_into(f"<{len(hook)}I", body, reveal - BASE_ADDR, *hook)

    buf[EXE_HEADER:] = body
    return bytes(buf), {"ship": w_ship, "battle": w_battle}


def main():
    raw = open("work/source/disc/SLPS_008.54", "rb").read()
    patched, widths = apply_vwf_patch(raw)

    os.makedirs("work/ui", exist_ok=True)
    with open("work/ui/vwf_widths.json", "w", encoding="utf-8") as f:
        json.dump(widths["ship"], f, indent=2, sort_keys=True)
    with open("work/ui/vwf_widths_battle.json", "w", encoding="utf-8") as f:
        json.dump(widths["battle"], f, indent=2, sort_keys=True)

    from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
    md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    body = patched[EXE_HEADER:]
    for label, addr, cnt in [
        ("HOOK_WORDWRAP", HOOK_WORDWRAP, 48),
        ("HOOK_NEWLINE", HOOK_NEWLINE, 17),
        ("HOOK_RAST_ADDR", HOOK_RAST_ADDR, 16),
        ("HOOK_CACHE_KEY", HOOK_CACHE_KEY, 13),
        ("HOOK_CACHE_STORE", HOOK_CACHE_STORE, 13),
        ("HOOK_WIDTH_ADDR", HOOK_WIDTH_ADDR, 16),
        ("HOOK_SPRITE_ADDR", HOOK_SPRITE_ADDR, 16),
    ]:
        print(f"=== {label} ===")
        off = addr - BASE_ADDR
        for ins in md.disasm(body[off : off + cnt * 4], addr):
            print(f"  0x{ins.address:08X}: {ins.mnemonic:8s} {ins.op_str}")

    avg_s = sum(widths["ship"][c] for c in "etaoinshrdlu") / 12.0
    avg_b = sum(widths["battle"][c] for c in "etaoinshrdlu") / 12.0
    print(f"\nDual VWF ready: Ship 320px avg={avg_s:.2f}px (1:1 Fusion 12px) | Battle 512px avg={avg_b:.2f}px (2x Int Fusion 12px)")


if __name__ == "__main__":
    main()
