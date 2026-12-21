# Changelog — Assault Suits Valken 2 (PS1, SLPS-00854) English Translation

## v0.8.4 (2026-12-21)

### Press Circle to reveal dialogue
- Circle replaces Square. The renderer consumes the Circle press for the current text run and leaves other pressed buttons intact. Normal typing speed is unchanged.
- The hook uses eight additional stack bytes. Disc readback and 13 MIPS input and timing cases passed with glyph drawing stubbed. Full script input ordering and real hardware remain untested.

## v0.8.3 (2026-12-21)

### Press Square to reveal dialogue
- Restored original typing speed and removed the v0.8.2 multiplier option. Tap Square on controller 1 during typing to show the remainder of the current text run. Use the usual advance button afterward.
- The hook at `0x800391BC` reads the game's pressed edge at `0x800CFB32` and uses native zero delay for active style-0 auto-wrap text. Holding Square does not trigger another reveal. No stack expansion or script input changes.
- Verified disc readback and ten MIPS cases using the game pad and timing routines with glyph drawing stubbed. In-game page boundaries, possible Square bindings and real PS1 frame load on long pages still need playtesting. Archived v0.8.2 as a verified xdelta.

## v0.8.2 (2026-12-21)

### Faster dialogue
- Added `--dialogue-speed 1|2|3|4` to both `build_patch.py` and `patch_exe_only.py`. The local BIN/CUE uses the new default of 3. Use 1 for original timing. This is a build option.
- Style-0 auto-wrap text can draw up to three printable characters per normal update. The hook at `0x80039664` returns through the original length check. It leaves control characters, suspended tasks, instant rendering and page input handling on their original paths.
- The PS1 renderer uses eight extra stack bytes and code at `0x800875C0` in the unused font region. Isolated MIPS checks passed for all accelerated settings. In-game window classification, frame load and real hardware remain unverified.
- Verified the v0.8.2 executable by disc readback and the v0.8.1 xdelta by SHA-256 round trip.

## v0.8.1 (2026-12-21)

### Fix Overlapping Battle MENU Rows (`SLPS_008.54`)
- `HOOK_NEWLINE` (`0x80087710`) from v0.2.14 compacted the line pitch for **every** `512×240` window, which squashed the Battle command menu (`MOVE` / `COCKPIT` / `WAIT` / `SYSTEM` / `TURN END`) so the rows overlapped each other and the cursor highlight.
- The compact `12 px` pitch now applies only to Style-0 auto-wrap dialogue windows (font style `0($a0) == 0` and auto-wrap `0x2F($a0) != 0`) in `512×240` Battle. Battle menus, HUD windows, and all `320×240` screens keep the original line spacing.
- Built `valken2_en_v0.8.1.bin` / `.cue` via `tools/patch_exe_only.py`; v0.8.0 kept as `work/output/valken2_en_v0.8.0.xdelta`.

## v0.8.0 (2026-12-17)

### First Public Release (`SLPS-00854`)
- Packaged the first public English translation patch (`AssaultSuitsValken2-English-v0.8.0.xdelta`, `37,147,889` bytes) covering all changes through `v0.2.14`:
  - **100% script translation (`ELS.BIN`)**: all `3,217` unique strings (`6,236` occurrences across `340` script files), rebuilt in-place at `LBA 14984` (`4,360/4,360` sectors).
  - **Pilot records (`PRM.BIN`) & EXE (`SLPS_008.54`)**: all `32` pilot records and both memory-card strings.
  - **UI textures (`DATA.BIN`)**: all `4` Japanese UI `.TIM` textures (`DATA_0211`, `DATA_0569`, `DATA_0821`, `DATA_0839`) patched in-place.
  - **FMV captions (`MOV1`–`MOV3`)**: all `26` stage-intro `.STR` FMVs (`2,979` burned-in caption frames) replaced in-place with centered English captions.
  - **Dual-resolution `GPUSTAT`-aware VWF (`SLPS_008.54`)**: `1:1` native Fusion Pixel 12px in `320×240` Hangar/Title/Menus and crisp `2×` integer Fusion Pixel 12px in `512×240` Battle, with separate VRAM glyph cache keys, uniform kerning, real-time word-wrapping, and compact Battle line pitch.
- Verified bit-exact `xdelta3` round-trip decode from `Assault Suits Valken 2 (Japan).bin` (`416,849,664` bytes, SHA-256 `49daf70182b06aae51d4f927bb2df4a1738e3fdbaffb4e8d67bbb20cc942cc76`) to `v0.8.0` (`416,849,664` bytes, SHA-256 `a36bd82a41d8d8b5ffd5e56464922bcc487b826fb9e26ffb677b1cb9159a5e56`).

## v0.2.14 (2026-12-16)

### Compact Vertical Line Pitch in `512×240` Battle (`SLPS_008.54`)
- Added `HOOK_NEWLINE` (`0x80087710`, hooked at `0x8003911C`) in `tools/vwf_patch.py`: in `512×240` Battle mode (`GPUSTAT` bit 18 == 1), reduces the extra vertical line spacing from `4 px` to `0 px` (`dy = 12 px`, still leaving `1–2 px` of clear air between Fusion Pixel 12px lines) so `[Speaker]` + **4 body lines** (`59 px` total) fit completely inside the `63 px`-tall Battle dialogue box instead of spilling below the bottom border.
- `320×240` Ship/Hangar/Menu screens keep the original `16 px` (`12 + 4`) line pitch untouched.
- Built `valken2_en_v0.2.14.bin` / `.cue` via `tools/patch_exe_only.py`.

## v0.2.13 (2026-12-16)

### Real-Time `GPUSTAT`-Aware Word-Wrapping (`SLPS_008.54` + `ELS.BIN`)
- Added `HOOK_WORDWRAP` (`0x80087640`, hooked into the style-0 space handler at `0x80039510`) in `tools/vwf_patch.py`: on every space `' '`, it peeks ahead through the next word using the active `GPUSTAT` width table (`VWF_TBL_SHIP` in `320×240` Hangar/Menus, `VWF_TBL_BATTLE` in `512×240` Battle) and `box_w` (`0x26($s1)`). If the next word would exceed the active window's wrap width, it swallows the space and jumps straight to the newline handler (`0x80039404`), eliminating mid-word splits everywhere in the game.
- Added `--unwrap` mode to `tools/rewrap_dialogue.py` and unwrapped soft `\n` line breaks across `1,893` speaker-tagged dialogue entries in `work/translation/en/els_strings_work.json` (preserving `[Speaker]\n`, standalone `...`/`?!` lines, title cards, and menus) so every dialogue flows cleanly into whatever box width is active (`216 px` in Hangar, `280 px` in Battle).
- Rebuilt `ELS.BIN` in-place at `LBA 14984` (`4,360/4,360` sectors) and `SLPS_008.54` into `valken2_en_v0.2.13.bin` / `.cue`.

## v0.2.12 (2026-12-16)

### Crisp Pure 2× Integer Fusion Pixel 12px for `512×240` Battle (`SLPS_008.54`)
- Replaced the bilinear-stretched `1.45×` Fusion Pixel 10px Battle font in `tools/vwf_patch.py` (which caused uneven 1px/2px stems and shorter letters) with **exact 2× horizontal integer-doubled Fusion Pixel 12px** — the exact same 12px Hangar/Ship font with zero bilinear resampling, 100% uniform pixel strokes, and identical 12px height (only `'W'` is symmetrically trimmed by 3 interior columns to fit the 16×12 VRAM tile).
- Built `valken2_en_v0.2.12.bin` / `.cue` via `tools/patch_exe_only.py`.

## v0.2.11 (2026-12-16)

### Separate Ship & Battle VRAM Glyph Cache Keys (`SLPS_008.54`)
- Fixed the `512×240` Battle font collision where ASCII letters previously rendered in `320×240` (Title/Warning/Ship) stayed cached in the 128-slot VRAM glyph cache (`0x80095548`) and reused their narrow `320×240` bitmaps inside wide `512×240` Battle sprites.
- Added `HOOK_CACHE_KEY` (`0x80087760`, hooked at `0x800156E4`) and `HOOK_CACHE_STORE` (`0x800877A0`, hooked at `0x80015748`) in `tools/vwf_patch.py` to OR `0x0080` into ASCII cache keys when `GPUSTAT` bit 18 (`0x00040000`) is set, so `320×240` and `512×240` glyphs occupy separate VRAM cache slots with zero collision.
- Built `valken2_en_v0.2.11.bin` / `.cue` via `tools/patch_exe_only.py`.

## v0.2.10 (2026-12-16)

### Dual-Resolution `GPUSTAT`-Aware VWF (`SLPS_008.54`)
- Upgraded `tools/vwf_patch.py` to check PS1 hardware register `GPUSTAT` (`0x1F801814`) bit 18 (`0x00040000`) at runtime in `HOOK_RAST_ADDR` (`0x800877E0`), `HOOK_WIDTH_ADDR` (`0x80087960`), and `HOOK_SPRITE_ADDR` (`0x800879A0`):
  - **`320×240` mode** (Title, Warning, Ship, Menus): uses exact 1:1 native **Fusion Pixel 12px** (`0x80086800`, width table `0x80087900`, avg lowercase `4.50 px` + `1 px` kerning) with zero fractional resampling.
  - **`512×240` mode** (Battle): automatically switches to `1.45×` aspect-compensated **Fusion Pixel 10px** (`0x80085E00`, width table `0x80087880`, avg lowercase `5.50 px` + `1 px` kerning) so battle dialogue and battle menu descriptions are no longer horizontally squeezed.
- Built `valken2_en_v0.2.10.bin` / `.cue` via `tools/patch_exe_only.py`.

## v0.2.9 (2026-12-16)

### Uniform 1 px Kerning Across All Windows (`SLPS_008.54`)
- Clamped inter-character spacing at `0x80039614` to `max(1, spacing >> 1)` (`sra $a0, $v1, 1; sltiu $v1, $a0, 1; addu $a0, $a0, $v1`), fixing windows that set `spacing = 0` (such as the upper `WARNING` box `Preparing to load data`) so they match the crisp `1 px` kerning of the lower `WARNING` box and dialogue windows.
- Built `valken2_en_v0.2.9.bin` / `.cue` via `tools/patch_exe_only.py`.

## v0.2.8 (2026-12-16)

### Full Dialogue Reflow for Native 1:1 Fusion Pixel 12px
- Updated `tools/rewrap_dialogue.py` to reflow **all** speaker-tagged dialogue rows (`1,650` rows) to cleanly fill up to `210 px` per line using exact native 1:1 Fusion Pixel 12px widths (`space = 3 + 1 = 4 px`, `char = w + 1 px`), eliminating leftover 4-line wraps and wasted right-side margin (e.g., Lina's `U0079` now fits cleanly on 3 body lines without overlapping the portrait).
- Built `valken2_en_v0.2.8.bin` / `.cue` (`ELS.BIN` in-place `4,360/4,360` sectors at `LBA 14984`).

## v0.2.7 (2026-12-16)

### Exact 1:1 Native Fusion Pixel 12px VWF (`SLPS_008.54`)
- Eliminated fractional bilinear horizontal stretching (which caused uneven stem thickness on pixel glyphs) and switched `tools/vwf_patch.py` to **exact 1:1 native `fusion-pixel-12px-proportional-latin.ttf`** (`16×12` 1-bpp, `24` bytes/glyph at `0x80086800`, avg lowercase `4.50 px` + `1 px` game kerning).
- Patched `0x80040174` (`slti $v0, $a0, 12`) and removed the 12th-row clear at `0x80040180`/`0x80040188` so all 12 native rows of Fusion Pixel 12px render pixel-for-pixel cleanly.
- Built `valken2_en_v0.2.7.bin` / `.cue` via `tools/patch_exe_only.py`.

## v0.2.6 (2026-12-16)

### Ship Intermission (`320×240`) + Battle (`512×240`) Dual-Mode VWF & Wrap Fix
- Tuned Fusion Pixel horizontal stretch in `tools/vwf_patch.py` from `1.5×` to `1.2×` (`avg lowercase 4.75 px` + `1 px` game kerning) so text looks natural on both `320×240` ship intermission screens and `512×240` battle screens.
- Calibrated the `320×240` ship dialogue box wrap width (`216 px`, strictest in the game) and word-wrapped the remaining `9` rows exceeding `210 px` via `tools/rewrap_dialogue.py`, achieving **0 mid-word wraps** and **0 rows exceeding 3 body lines** across all 2,513 dialogue lines.
- Built `valken2_en_v0.2.6.bin` / `.cue` (`ELS.BIN` in-place `4,360/4,360` sectors at `LBA 14984`).

## v0.2.5 (2026-12-16)

### Line-Break & Kerning Fix
- Removed double inter-character spacing in `tools/vwf_patch.py` (`adv = ink_w` instead of `ink_w + 1`, letting the game's own `+1 px` kerning at `0x80039638` provide the crisp 1 px gap; space `' '` set to `4 px` + `1 px` = `5 px`), keeping the exact `1.5×` Fusion Pixel glyph shapes while freeing ~35 px per line.
- Calibrated exact dialogue box wrap width (`245 px`) from in-game screenshots and ran `tools/rewrap_dialogue.py` (`max_px = 242 px`) across all speaker-tagged dialogue (`199` rows cleanly word-wrapped) so no dialogue line triggers mid-word character wrapping.
- Rebuilt `SLPS_008.54`, `ELS.BIN` (in-place `4,360/4,360` sectors at `LBA 14984`), and `ELS.TAZ` incrementally into `valken2_en_v0.2.5.bin` / `.cue` via `tools/patch_exe_els.py`.

## v0.2.4 (2026-12-16)

### Fusion Pixel Font VWF (`SLPS_008.54`)
- Switched the `16×11` aspect-compensated VWF bitmap font in `tools/vwf_patch.py` to **Fusion Pixel Font** (`TakWolf/fusion-pixel-font` v2026.11.10, `fusion-pixel-10px-proportional-latin.ttf`, `1.5×` horizontal stretch for `512×240`, avg lowercase width `6.75 px`).
- Added `tools/patch_exe_only.py` for fast incremental `SLPS_008.54` rebuilds preserving all 26 patched ACT FMVs, 4 translated `.TIM` textures, 32 `PRM` pilots, and in-place `ELS.BIN`.

## v0.2.3 (2026-12-15)

### Wide 16×11 Aspect-Corrected VWF Font (`SLPS_008.54`)
- Fixed horizontal font squeezing on the game's `512×240` (`0.625` horizontal pixel aspect) display:
  - Generated a crisp `16×11` 1-bpp proportional English font (`1.55×` horizontal compensation, `94` glyphs × `22` bytes = `2,068` bytes) at `0x80086800` inside the unused static kanji `.rodata` area (avg lowercase width `7.25 px`).
  - Patched `0x80015750` to allocate `16×12` 4-bpp VRAM cache tiles for ASCII glyphs (matching Kanji) and redirected `0x8004018C` into the game's built-in `16×11` rasterizer at `0x8004011C`.
  - Widened style 0 space (`' '`) width at `0x80039508` from `2` to `5` px.

## v0.2.2 (2026-12-15)

### FMV Stage-Intro Captions (`MOV1/ACT01.STR`–`MOV3/ACT25.STR`)
- Identified burned-in Japanese location captions in the bottom black letterbox bar of all `26` stage-intro `.STR` FMVs (`ACT01`–`ACT25`, including `ACT11A`/`ACT11B`).
- Rendered crisp, centered English location captions preserving original fade-in/fade-out brightness via `tools/patch_str_captions.py` (`2,979` frames) and injected them directly in-place into `valken2_en_v0.2.2.bin` via `jPSXdec v2.1` (`tools/apply_jpsxdec_str.py`), preserving all XA ADPCM audio sectors, timing, and EDC/ECC.

## v0.2.1 (2026-12-15)

### Bug Fix — In-Place `ELS.BIN` Packing (`LBA 14984`)
- Added NUL-terminated suffix deduplication to `tools/build_patch.py` so the rebuilt English `ELS.BIN` shrinks below the original `4,360` sectors and writes **100% in-place** at the original `LBA 14984` (zeroing any trailing slack sectors).
- Eliminates all leftover Japanese `ELS.BIN` bytes from the disc image and avoids relocating `ELS.BIN` into `DUMMY.DA`, ensuring all Options menu descriptions (`ELS/0492`: Stereo/Mono, BGM, SE, Vibration, Battle Animation, etc.) and all scripts load in English.

## v0.2.0 (2026-12-15)

### UI Textures (`.TIM`)
- Decoded and visually inspected all `165` `.TIM` textures in `DATA.BIN` (`61` raw + `104` LZSS-compressed) via `tools/dump_tims.py` and `tools/make_tim_sheets.py`.
- Identified all `4` Japanese UI `.TIM` textures and translated them pixel-perfectly using the game's own VWF pixel font (`tools/patch_tims.py`), preserving exact CLUT palettes, borders, and byte sizes for in-place patching inside `DATA.BIN`:
  - `DATA_0211.tim`: Save/Load complete & No save data status banner
  - `DATA_0569.tim`: Load Memory Card dialog messages
  - `DATA_0821.tim`: Save Memory Card dialog messages
  - `DATA_0839.tim`: Equipment Compatibility Legend (`[ Weapon List for Current Unit & Type ]`)

### Cross-Chunk Polish & FMV Audio Audit (Whisper)
- Fixed Engrish typos in original ASCII UI strings (`ANTI-AIRCRFT GUN` -> `ANTI-AIRCRAFT GUN`, `NO  USEABLE  ITEM` -> `NO  USABLE  ITEM`, `DEF;` -> `DEF:`).
- Extracted all `34` PS1 `.STR` FMV XA ADPCM audio tracks (`MOV1`–`MOV4`) to 16 kHz mono WAV (`tools/extract_str_audio.py`) and transcribed all `34` with portable `whisper.cpp` + `ggml-small.bin` (`tools/transcribe_fmvs.py`): confirmed **0 spoken Japanese dialogue tracks** (all 34 FMVs are instrumental BGM and mecha/battle SFX).

### Emulator & Debug Kit
- Installed portable **DuckStation** in `work/emulator/duckstation/` with muted `settings.ini` (`Backend = Null`, `OutputMuted = true`, `PINE` IPC on port `28012`), plus `tools/debug_kit/pine_client.py` and `tools/debug_kit/savestate_reader.py`.

## v0.1.0 (2026-12-15)

### Analysis & Tooling
- Reverse-engineered the PS1 ISO9660 disc layout (`47` files) and the five `.TAZ`/`.BIN` archives (`CMT`, `DATA`, `ELS`, `PRM`, `WPN`; `2,908` subfiles total).
- Reverse-engineered `0x80017120` (Haruhiko Okumura LZSS decompressor) and `0x80022E0C` (Pearson double-hash `.TAZ` filename lookup table).
- Reverse-engineered the compiled `ELS` script format (8-uint32 header, `uint16[]` string offset table `sec3`, null-terminated Shift-JIS string pool `sec4`) and `PRM` 132-byte pilot record layout.
- Built extraction, stripping, validation, coverage scanning, and Yellow Book Mode 2 Form 1 EDC/ECC disc-rebuilding tools:
  - `tools/psx_iso.py`, `tools/taz_archive.py`, `tools/psx_edc_ecc.py`
  - `tools/extract_all.py`, `tools/strip_jp.py`, `tools/validate_translation.py`, `tools/coverage_scan.py`
  - `tools/build_patch.py`

### Variable-Width Font (VWF)
- Implemented `tools/vwf_patch.py` for `SLPS_008.54`:
  - Left-aligned all 94 1-bpp 8×11 ASCII glyphs at `0x80074240`.
  - Placed a 96-byte proportional width table at `0x80087900` (inside unused tail of static JIS Level-1 kanji `.rodata`, 100% clear of BSS/heap and real PS1 hardware safe).
  - Hooked `get_glyph_width` (`0x80015560` -> `0x80087960`) and `build_glyph_sprite` (`0x800157BC` -> `0x80087990`) for style 0 ASCII text (average lowercase width `4.42 px`).

### Debug Tools
- Created `tools/debug_kit/` (`game_addrs.py`, `gdb_client.py`, `emu_ctrl.py`, `debug_ops.py`) and documented all verified `SLPS_008.54` addresses, portable muted emulator control, safe-halt hot reload, and hardware boundaries in `docs/debug_tools.md`.

### Glossary & Translation
- Built `work/glossary/glossary.json` with 25 named characters, 13 generic speaker tags, organizations, ships, locations, ranks, and mecha terms.
- Translated 100% of extracted Japanese text with three-stage review (accuracy, editorial, proofreading):
  - `ELS.BIN`: 3,217 unique strings (6,236 total occurrences across 340 script files)
  - `PRM.BIN`: 32 pilot records (mirrored across `PRM/0642.bin` and `PRM/0610..0641.bin`)
  - `SLPS_008.54`: 2 memory-card save strings
- Verified 0 unsupported characters, 0 lines exceeding 240 px under VWF, 100% `▼` page-wait parity, and 0 remaining Shift-JIS strings on the rebuilt disc image (`work/output/valken2_en_v0.1.0.bin` / `.cue`).
