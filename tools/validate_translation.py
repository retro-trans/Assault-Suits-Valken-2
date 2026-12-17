#!/usr/bin/env python3
"""Merge translation chunks and validate encoding, glossary names, page markers, and VWF widths."""

import glob
import json
import os
import re
import sys

TRANS_DIR = "work/translation/en"
CHUNKS_DIR = os.path.join(TRANS_DIR, "chunks")


def pixel_width(line: str, widths: dict) -> int:
    w = 0
    for ch in line:
        if ch == "▼":
            w += 12
        elif ch == " ":
            w += widths.get(" ", 3)
        else:
            w += widths.get(ch, 6)
    return w


def merge_chunks():
    chunk_files = sorted(glob.glob(os.path.join(CHUNKS_DIR, "chunk_*_work.json")))
    merged = []
    for cf in chunk_files:
        merged.extend(json.load(open(cf, "r", encoding="utf-8")))
    out_path = os.path.join(TRANS_DIR, "els_strings_work.json")
    json.dump(merged, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return merged


def sanitize_and_validate(rows, fix=False):
    widths = json.load(open("work/ui/vwf_widths.json", encoding="utf-8"))
    gl = json.load(open("work/glossary/glossary.json", encoding="utf-8"))
    allowed_tags = {c["en_tag"] for c in gl["characters"]} | set(gl["speaker_tags_generic"].values())

    replacements = {
        "…": "...",
        "‥": "..",
        "—": "-",
        "–": "-",
        "’": "'",
        "‘": "'",
        "“": '"',
        "”": '"',
        "×": "x",
        "　": " ",
    }

    empty_ids = []
    bad_chars = []
    missing_tri = []
    wide_lines = []
    unknown_tags = set()

    for r in rows:
        en = r.get("en", "")
        if not en.strip():
            empty_ids.append(r["id"])
            continue
        if fix:
            for k, v in replacements.items():
                en = en.replace(k, v)
            r["en"] = en

        for ch in en:
            if ch != "▼" and ch != "\n" and not (0x20 <= ord(ch) <= 0x7E):
                bad_chars.append((r["id"], ch, f"U+{ord(ch):04X}"))
                break

        if "▼" in r["jp"] and "▼" not in en:
            missing_tri.append(r["id"])

        m = re.match(r"^\[([^\]]+)\]\n", en)
        if m and m.group(1) not in allowed_tags:
            unknown_tags.add(m.group(1))

        for line in en.split("\n"):
            pw = pixel_width(line, widths)
            if pw > 240:
                wide_lines.append((r["id"], pw, line[:60]))

    print(f"Total rows: {len(rows)}")
    print(f"Empty translations: {len(empty_ids)}")
    print(f"Unsupported chars: {len(bad_chars)} {bad_chars[:10]}")
    print(f"Missing '▼' markers: {len(missing_tri)} {missing_tri[:10]}")
    print(f"Lines > 240px (VWF): {len(wide_lines)}")
    if wide_lines[:10]:
        for wid, pw, txt in wide_lines[:10]:
            print(f"  {wid} ({pw}px): {txt}")
    if unknown_tags:
        print(f"Non-glossary speaker tags: {sorted(unknown_tags)[:15]}")

    return len(empty_ids) == 0 and len(bad_chars) == 0


def main():
    fix = "--fix" in sys.argv
    rows = merge_chunks()
    ok = sanitize_and_validate(rows, fix=fix)
    if fix:
        out_path = os.path.join(TRANS_DIR, "els_strings_work.json")
        json.dump(rows, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
