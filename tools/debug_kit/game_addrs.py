"""Verified memory addresses and constants for Assault Suits Valken 2 (SLPS-00854)."""

# PS-X EXE layout
EXE_HEADER_SIZE = 0x800
EXE_LOAD_ADDR = 0x80010000
EXE_END_ADDR = 0x80091800
BSS_START_ADDR = 0x80091490  # Cleared by CRT0 at 0x8006D788; never place static code/data here

# Entry point
ENTRY_PC = 0x8006D788

# Archive & decompression routines
FN_LZSS_DECOMPRESS = 0x80017120   # Okumura LZSS (0x1000 ring, r=0xFEE, 0-filled)
FN_TAZ_OPEN = 0x80022B00          # Open archive ("DATA", "ELS", "PRM", "WPN", "CMT")
FN_TAZ_HASH_LOOKUP = 0x80022E0C   # Pearson double-hash filename -> (sector, size)
FN_TAZ_FILE_SIZE = 0x80023248     # Lookup file byte size by filename
STR_ARCHIVE_ELS = 0x800104DC      # "ELS"
STR_ARCHIVE_DATA = 0x80010170     # "DATA"
STR_ARCHIVE_PRM = 0x80010578      # "PRM"
STR_START_MES = 0x80010184        # "start.mes"

# ELS script interpreter
FN_ELS_LOAD_AND_START = 0x80025BE0  # Load and start an ELS script by filename
FN_ELS_ALLOC_CTX = 0x80025F84       # Allocate ELS interpreter context (script buffer at +0x40)
ELS_CTX_BUF_PTR_OFF = 0x40          # Pointer to loaded ELS script binary inside context

# Font & text rendering engine
FN_GET_GLYPH_WIDTH = 0x8001554C     # (char_idx, font_ctx) -> pixel width (style 0..5)
FN_CACHE_GLYPH_SLOT = 0x8001559C    # Allocate/find 128-slot dynamic VRAM glyph cache entry
FN_BUILD_GLYPH_SPRITE = 0x8001565C  # (char_code, font_ctx) -> build textured sprite + VRAM upload
FN_TEXT_PRINTER_LOOP = 0x80039240   # Main string printing & line-wrap loop
FN_RASTERIZE_GLYPH = 0x8003FC90     # 1-bpp -> 4-bpp glyph rasterizer (ASCII at 0x8004018C)
ADDR_ASCII_FONT_1BPP = 0x80074240   # 94 glyphs (0x21..0x7E), 8x11 1-bpp MSB-first (11B/glyph)
ADDR_STYLE_WIDTH_TABLES = 0x80073250 # Existing VWF width tables for UI styles 1..5 (5 * 64B)
ADDR_KANJI_FONT_1BPP = 0x80077B30   # JIS Level-1 Kanji 1-bpp bitmaps (up to 0x80087A00)

# VWF patch locations (inside unused tail of static kanji .rodata, 100% safe from BSS/heap)
VWF_TABLE_ADDR = 0x80087900         # 96-byte proportional width table for style 0 ASCII
VWF_HOOK_WIDTH_ADDR = 0x80087960    # Hook target from 0x80015568
VWF_HOOK_SPRITE_ADDR = 0x80087990   # Hook target from 0x800157BC
VWF_PATCH_SITES = (
    (0x80015560, 16),               # get_glyph_width style 0 ASCII branch
    (0x800157BC, 8),                # build_glyph_sprite style 0 ASCII width
    (0x80087900, 0xB4),             # VWF width table + both hooks
)

# Controller / BIOS pad routines
FN_BIOS_INIT_PAD = 0x80041694       # BIOS B0:12 InitPAD
FN_BIOS_START_PAD = 0x800416A4      # BIOS B0:13 StartPAD
FN_BIOS_STOP_PAD = 0x800416B4       # BIOS B0:14 StopPAD
FN_PAD_INIT_WRAPPER = 0x80041480    # Game pad initialization wrapper (sets 0x80087F20 = 1)
ADDR_PAD_READY_FLAG = 0x80087F20

# Memory card Japanese strings in SLPS_008.54
ADDR_MC_TITLE_SJIS = 0x80010E4C     # 64 bytes
ADDR_MC_SAVE_SJIS = 0x80010EB0      # 8 bytes

# PS1 standard button bitmasks (active-high after inversion)
BTN_SELECT = 0x0001
BTN_L3 = 0x0002
BTN_R3 = 0x0004
BTN_START = 0x0008
BTN_UP = 0x0010
BTN_RIGHT = 0x0020
BTN_DOWN = 0x0040
BTN_LEFT = 0x0080
BTN_L2 = 0x0100
BTN_R2 = 0x0200
BTN_L1 = 0x0400
BTN_R1 = 0x0800
BTN_TRIANGLE = 0x1000
BTN_CIRCLE = 0x2000
BTN_CROSS = 0x4000
BTN_SQUARE = 0x8000
