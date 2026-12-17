# Debug Tools — Assault Suits Valken 2 (SLPS-00854)

Project debug kit built following `debug_tools_guide.md`.

## Tool Table

| Tool | Purpose |
| --- | --- |
| `tools/debug_kit/game_addrs.py` | Verified `SLPS_008.54` addresses and PS1 button constants |
| `tools/debug_kit/gdb_client.py` | PS1 MIPS R3000A GDB Remote Serial Protocol (RSP) client |
| `tools/debug_kit/pine_client.py` | DuckStation PINE IPC client (RAM read/write, savestates, status on port `28012`) |
| `tools/debug_kit/savestate_reader.py` | Offline DuckStation `.sav` inspector & 2MB RAM pointer-diff tool |
| `tools/debug_kit/emu_ctrl.py` | Portable emulator start/stop/reset controller (muted, isolated to `work/emulator/`) |
| `tools/debug_kit/debug_ops.py` | Safe halt check, function call tracer, and EXE/VWF hot reload |
| `tools/coverage_scan.py` | Post-build Shift-JIS / half-width katakana coverage scanner |
| `tools/vwf_patch.py` | Variable-Width Font (VWF) patcher & Capstone verifier |

## Portable Emulator Setup (DuckStation)

1. Portable **DuckStation** is installed in `work/emulator/duckstation/` (with `portable.txt` and muted `settings.ini`: `OutputMuted = true`, `OutputVolume = 0`, `Backend = Null`, `PINE.Enabled = true`, `PINE.Slot = 28012`).
2. Place your legally dumped PS1 NTSC-J BIOS (e.g., `scph5500.bin`) into `work/emulator/duckstation/bios/` before launching.
3. Launch: `python tools/debug_kit/emu_ctrl.py start "work/output/valken2_en_v0.2.0.cue"`
4. Stop: `python tools/debug_kit/emu_ctrl.py stop`

## Verified `SLPS_008.54` Addresses

| Symbol | Address | Notes |
| --- | --- | --- |
| `EXE_LOAD_ADDR` | `0x80010000` | PS-X EXE load address (`0x81800` bytes; `0x800` header) |
| `ENTRY_PC` | `0x8006D788` | CRT0 entry point (zeros BSS starting at `0x80091490`) |
| `BSS_START_ADDR` | `0x80091490` | **Do not write** during hot reload or static patching |
| `FN_LZSS_DECOMPRESS` | `0x80017120` | Haruhiko Okumura LZSS (`0x1000` ring, `r=0xFEE`, zero-init) |
| `FN_TAZ_OPEN` | `0x80022B00` | Opens `CMT`/`DATA`/`ELS`/`PRM`/`WPN` `.TAZ` + `.BIN` |
| `FN_TAZ_HASH_LOOKUP` | `0x80022E0C` | Pearson double-hash filename lookup |
| `FN_ELS_LOAD_AND_START` | `0x80025BE0` | Loads an `.mes`/ELS script from `ELS.BIN` and starts it |
| `FN_ELS_ALLOC_CTX` | `0x80025F84` | Allocates ELS interpreter context (`+0x40` = script buffer ptr) |
| `FN_GET_GLYPH_WIDTH` | `0x8001554C` | Glyph pixel width lookup (styles `0..5`; patched at `0x80015560`) |
| `FN_CACHE_GLYPH_SLOT` | `0x8001559C` | 128-slot dynamic VRAM glyph cache (`0x3C0+col*4, 0x100+row*12`) |
| `FN_BUILD_GLYPH_SPRITE` | `0x8001565C` | Glyph rasterize + GPU sprite builder (patched at `0x800157BC`) |
| `FN_TEXT_PRINTER_LOOP` | `0x80039240` | Main text layout, line-wrap, and cursor-advance loop |
| `FN_RASTERIZE_GLYPH` | `0x8003FC90` | 1-bpp -> 4-bpp rasterizer (ASCII path at `0x8004018C`) |
| `ADDR_ASCII_FONT_1BPP` | `0x80074240` | 94 ASCII glyphs (`0x21..0x7E`), 8×11 1-bpp MSB-first (11B each) |
| `ADDR_STYLE_WIDTH_TABLES` | `0x80073250` | Built-in VWF width tables for UI styles `1..5` (5 × 64B) |
| `VWF_TABLE_ADDR` | `0x80087900` | Patched 96-byte VWF width table for style 0 ASCII (in unused kanji tail) |
| `VWF_HOOK_WIDTH_ADDR` | `0x80087960` | Style 0 ASCII width hook |
| `VWF_HOOK_SPRITE_ADDR` | `0x80087990` | Style 0 ASCII sprite width hook |
| `FN_BIOS_INIT_PAD` | `0x80041694` | BIOS `B0:12` InitPAD stub |
| `FN_PAD_INIT_WRAPPER` | `0x80041480` | Pad init wrapper (`0x80087F20` = ready flag) |
| `ADDR_MC_TITLE_SJIS` | `0x80010E4C` | Memory card save title (64 bytes) |
| `ADDR_MC_SAVE_SJIS` | `0x80010EB0` | Memory card save suffix (8 bytes) |

## Savestates

Store savestates in `work/emulator/states/` named `<version>_<scene>` (e.g., `v010_act01_briefing`, `v010_hangar_arms`).

## Hot Reload & Hardware Boundaries

- **Safe halt:** `debug_ops.py` checks `$pc`, `$ra`, and the top 256 bytes of `$sp` against `VWF_PATCH_SITES` before writing to RAM.
- **Must not overwrite:** `0x80091490..0x80091800` (BSS) and runtime heaps/GPU command lists above `0x80091800`.
- **Cannot hot-reload:** Pilot names already copied from `PRM.BIN` into active save/unit structs in RAM require loading a new stage or fresh savestate.
- **Real PS1 hardware safety:** All VWF code and tables sit inside the static `.rodata` tail of `SLPS_008.54` (`0x80087900..0x800879B4`); no memory map changes, no extra RAM allocation, and all R3000A load/branch delay slots are respected.
