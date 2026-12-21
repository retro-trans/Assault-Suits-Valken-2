# Assault Suits Valken 2 — translation project

An open toolchain for translating **Assault Suits Valken 2** (`重装機兵ヴァルケン2`, PlayStation, `SLPS-00854`), plus the English translation built with it.

## Contribute

The initial English translation, dual-resolution VWF, UI textures, and stage-intro FMV captions are complete in local test builds, and playtesting and human proofreading are in progress. If you want to contribute to this project or the next in any way — be it bug reports, proofreading, or playtesting — please join the Discord or open a GitHub issue:

- **[discord.gg/nZBZfTDfCP](https://discord.gg/nZBZfTDfCP)**
- **[GitHub Issues](https://github.com/retro-trans/Assault-Suits-Valken-2/issues)**

## Play it

The latest release is **[v0.8.4](https://github.com/retro-trans/Assault-Suits-Valken-2/releases/tag/v0.8.4)** for the Japanese PlayStation edition (**SLPS-00854**). It covers:

- All **3,217** unique script strings (`6,236` occurrences across `340` script files in `ELS.BIN`, rebuilt 100% in-place at `LBA 14984`)
- All **32** pilot records in `PRM.BIN` and both memory-card strings in `SLPS_008.54`
- All **4** Japanese UI `.TIM` textures in `DATA.BIN`
- All **26** stage-intro `.STR` FMV location captions (`ACT01.STR`–`ACT25.STR`)
- A **dual-resolution `GPUSTAT`-aware Variable-Width Font (VWF)** using [Fusion Pixel Font](https://github.com/TakWolf/fusion-pixel-font) (`1:1` native 12px in `320×240` Hangar/Title/Menus, crisp `2×` integer 12px in `512×240` Battle) with separate VRAM glyph cache keys, real-time word-wrapping, and compact Battle line pitch

### Apply

Press **Circle** while dialogue is typing to reveal the current text. Press again to continue.

In [Retro Trans](https://github.com/retro-trans/retro-trans-tools), choose Automatic, refresh the catalog, select your original or English v0.8.0 BIN, then choose Latest and Original format.

For manual installation, apply the full `.xdelta` patch to your own Japanese BIN/CUE dump (`Assault Suits Valken 2 (Japan).bin`, `416,849,664` bytes, SHA-256 `49daf70182b06aae51d4f927bb2df4a1738e3fdbaffb4e8d67bbb20cc942cc76`) using [DeltaPatcher](https://github.com/marco-calautti/DeltaPatcher), [xdelta3](https://github.com/jmacd/xdelta), or [Retro Trans](https://github.com/retro-trans/retro-trans-tools) (Apply xdelta):

| Your disc image | Patch |
| --- | --- |
| Japanese Original (`SLPS-00854`) | `AssaultSuitsValken2-English-v0.8.4.xdelta` |
| English v0.8.0 BIN | `AssaultSuitsValken2-English-v0.8.0-to-v0.8.4.xdelta` |

```sh
xdelta3 -d -s "Assault Suits Valken 2 (Japan).bin" AssaultSuitsValken2-English-v0.8.4.xdelta "Assault Suits Valken 2 (English v0.8.4).bin"
```

Point your `.cue` file at the patched `.bin` (or rename the patched `.bin` to match your `.cue`). Source and output checksums are in `README-v0.8.4.txt`, `SHA256SUMS.txt`, and `BUILD-MANIFEST.json`. A CHD must be unpacked to BIN/CUE first (`chdman extractcd`).

**Boot the patched image fresh and load an in-game memory-card save.** Emulator save states can retain the previous executable and VRAM cache.

## Translate it

Fork the repo to fix the English or translate the game into another language. You need your own Japanese copy of **Assault Suits Valken 2 (`SLPS-00854`)** as `Assault Suits Valken 2 (Japan).bin` / `.cue`. This repository contains no disc image, no original game data, and no dump of the original Japanese script.

```sh
python tools/extract_all.py                          # extract Japanese text from your own disc
#   ... edit work/translation/en/*_work.json ...
python tools/validate_translation.py                 # check encoding, markers, and empty lines
python tools/strip_jp.py                             # write clean *.en.json before committing
python tools/build_patch.py --version 0.2.14         # rebuild patched BIN/CUE into work/output/
```

For fast incremental builds after editing only the VWF/EXE or dialogue:

```sh
python tools/patch_exe_only.py --src work/output/valken2_en_v0.2.14.bin --version 0.2.15
python tools/patch_exe_els.py  --src work/output/valken2_en_v0.2.14.bin --version 0.2.15
```

## What is here

| Path | Contents |
|---|---|
| `tools/` | Disc ISO/EDC/ECC tools, `.TAZ`/Okumura LZSS archive codec, extractor, VWF + real-time word-wrap patcher, `.TIM` and `.STR` caption patchers, validator, and build scripts |
| `tools/debug_kit/` | PlayStation memory/savestate inspection and emulator verification helpers |
| `work/translation/en/*.en.json` | Stripped English translation tables (`els_strings.en.json`: 3,217 strings, `prm_pilots.en.json`: 32 pilot records, `exe_strings.en.json`: 2 strings) |
| `work/glossary/glossary.json` | Project terminology glossary (characters, factions, mecha, ranks, and locations) |
| `work/ui/patched_tims/` | Translated UI `.TIM` textures and `.png` previews (`DATA_0211`, `DATA_0569`, `DATA_0821`, `DATA_0839`) |
| `work/ui/fonts/fusion-pixel/` | Fusion Pixel 12px Latin font and OFL licenses |
| `work/ui/vwf_widths*.json` | Measured VWF glyph width tables for `320×240` Ship and `512×240` Battle |
| `docs/debug_tools.md` | Debug tooling and DuckStation verification notes |
| `BASE_RULES.md` | Translation, editorial, and verification workflow rules |
| `CHANGELOG.md` | Build-by-build history of changes and fixes |

## Using these tools

Prerequisites: **Python 3.10+** with `Pillow` and `capstone` (`pip install pillow capstone`), plus your own Japanese `Assault Suits Valken 2 (Japan).bin` / `.cue` placed in the project root. Re-encoding `.STR` FMV captions (`tools/apply_jpsxdec_str.py`) additionally requires Java and `jPSXdec`.

All disc sector rebuilds compute full Yellow Book Mode 2 Form 1 EDC/ECC checksums (`tools/psx_edc_ecc.py`) and keep `ELS.BIN`, `DATA.BIN`, `PRM.BIN`, `SLPS_008.54`, and `.STR` movies in-place at their original LBAs for real PlayStation hardware compatibility.

## Do not sell this

This patch is free. Do not sell it, and do not sell anything made with it — no pre-patched discs or images, no loaded memory cards or consoles, and no paywalled or ad-gated downloads.

This is an unofficial fan translation of *Assault Suits Valken 2* (originally developed by NCS / Masaya). Players must supply their own copy of the game.

## Credits

We use [Fusion Pixel Font by TakWolf](https://github.com/TakWolf/fusion-pixel-font) (SIL Open Font License 1.1) for the variable-width English font. Thank you to its creators and contributors.

FMV caption replacement uses [jPSXdec](https://github.com/m35/jpsxdec).

| Role | |
|---|---|
| Project lead | pow |
| Playtesting | pow |

Reverse engineering, tooling, and initial translation passes were done with AI assistance (Google Antigravity / Gemini), directed and playtested by pow. The translation is machine-produced and then edited; human proofreading is ongoing.

## Status

The first public release is **[v0.8.0](https://github.com/retro-trans/Assault-Suits-Valken-2/releases/tag/v0.8.0)**; human proofreading and full-game playtesting are ongoing. See [CHANGELOG.md](CHANGELOG.md) for the complete build history.

- **Script translation (`ELS.BIN`)**: 3,217 / 3,217 unique strings translated (`0` missing, `0` unsupported characters)
- **Pilot records (`PRM.BIN`) & EXE**: 32 / 32 pilot records and 2 / 2 memory-card strings translated
- **UI `.TIM` textures (`DATA.BIN`)**: 4 / 4 Japanese UI textures translated
- **FMV `.STR` captions (`MOV1`–`MOV3`)**: 26 / 26 stage-intro FMVs (`2,979` caption frames) translated; Whisper audio audit confirmed 0 spoken Japanese dialogue lines
- **Human proofreading & full-game playtesting**: in progress
