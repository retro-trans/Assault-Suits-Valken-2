#!/usr/bin/env python3
"""Measure exact dialogue box pixel width from in-game screenshots and word-wrap ELS dialogue."""

import json
import re
import sys

WIDTHS_PATH = "work/ui/vwf_widths.json"
ELS_PATH = "work/translation/en/els_strings_work.json"


def char_advance(ch: str, widths: dict, spacing_half: int = 1) -> int:
    if ch == "▼":
        return 12 + spacing_half * 2
    if ch == " ":
        # 0x80039508: addiu $v1, $v1, 3 (where $v1 = spacing >> 1 -> 4px total)
        return 3 + spacing_half
    return widths.get(ch, 5) + spacing_half


def line_px(s: str, widths: dict, spacing_half: int = 1) -> int:
    return sum(char_advance(c, widths, spacing_half) for c in s)


def word_wrap_body(body: str, max_px: int, widths: dict, spacing_half: int = 1) -> str:
    """Reflow dialogue body text at word boundaries to <= max_px per line."""
    # Preserve trailing '▼' attached to last word
    has_tri = body.endswith("▼")
    core = body[:-1] if has_tri else body
    trailing_space_before_tri = has_tri and core.endswith(" ")
    if trailing_space_before_tri:
        core = core[:-1]

    # Join existing soft line wraps into words, EXCEPT keep standalone short interjection lines
    # like "......" or "?!" on their own line if they were separated in the original.
    raw_lines = core.split("\n")
    paragraphs = []
    cur = []
    for rl in raw_lines:
        s = rl.strip()
        if not s:
            continue
        if s in ("...", "......", "?!", "!?") and not cur:
            paragraphs.append(s)
        else:
            cur.append(s)
    if cur:
        paragraphs.append(" ".join(cur))

    out_lines = []
    for p_idx, para in enumerate(paragraphs):
        words = para.split(" ")
        is_last_para = p_idx == len(paragraphs) - 1
        if is_last_para and has_tri:
            words[-1] = words[-1] + (" ▼" if trailing_space_before_tri else "▼")

        cur_line = ""
        for w in words:
            cand = f"{cur_line} {w}" if cur_line else w
            if not cur_line or line_px(cand, widths, spacing_half) <= max_px:
                cur_line = cand
            else:
                out_lines.append(cur_line)
                cur_line = w
        if cur_line:
            out_lines.append(cur_line)

    return "\n".join(out_lines)


def main():
    apply_changes = "--apply" in sys.argv
    unwrap_mode = "--unwrap" in sys.argv
    widths = json.load(open(WIDTHS_PATH, encoding="utf-8"))

    # Measured from 320x240 ship box screenshot: box width = 216px (strictest in game!)
    sp_use = 1
    safe_px = 99999 if unwrap_mode else 210  # --unwrap lets runtime HOOK_WORDWRAP wrap to active box width
    print(f"Target mode: {'UNWRAP (runtime HOOK_WORDWRAP)' if unwrap_mode else f'wrap <= {safe_px}px'} (spacing_half={sp_use})")

    # 2. Scan all speaker-tagged dialogue rows in els_strings_work.json
    rows = json.load(open(ELS_PATH, encoding="utf-8"))
    changed = 0
    over_4_lines = []
    samples = []

    for r in rows:
        en = r["en"]
        m = re.match(r"^(\[[^\]]+\])\n(.*)$", en, re.S)
        if not m:
            continue
        tag, body = m.group(1), m.group(2)
        # Skip [ ACT XX-YY ] title cards and multi-line tutorial help popups
        if tag.startswith("[ ACT ") or r["id"] in ("U3198", "U3201", "U3208", "U3214", "U3215"):
            continue
        # Reflow ALL dialogue rows cleanly to fill up to safe_px (eliminating 4-line leftovers and ragged short lines!)
        new_body = word_wrap_body(body, safe_px, widths, sp_use)
        new_en = f"{tag}\n{new_body}"
        if new_en != en:
            changed += 1
            if len(samples) < 12:
                samples.append((r["id"], en, new_en))
            if len(new_body.split("\n")) > 3:
                over_4_lines.append((r["id"], len(new_body.split("\n")), new_en))
            if apply_changes:
                r["en"] = new_en

    print(f"\nDialogue rows needing word-wrap: {changed}")
    print(f"Rows with >3 body lines after wrap: {len(over_4_lines)}")
    print("\n=== Sample rewraps ===")
    for uid, old, new in samples[:8]:
        print(f"  {uid}:")
        print(f"    OLD: {old!r}")
        print(f"    NEW: {new!r}")
    if over_4_lines[:8]:
        print("\n=== Sample >3 body lines ===")
        for uid, nl, txt in over_4_lines[:8]:
            print(f"  {uid} ({nl} body lines): {txt!r}")

    if apply_changes:
        json.dump(rows, open(ELS_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(f"\nAPPLIED {changed} word-wraps to {ELS_PATH}")
    else:
        print("\nDry run complete (pass --apply to write).")


if __name__ == "__main__":
    main()
