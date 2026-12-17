#!/usr/bin/env python3
"""Strip Japanese script text from working translation JSONs to produce git-safe *.en.json files."""

import glob
import json
import os

TRANS_DIR = "work/translation/en"


def strip_file(work_path: str):
    out_path = work_path.replace("_work.json", ".en.json")
    data = json.load(open(work_path, "r", encoding="utf-8"))
    cleaned = []
    for row in data:
        new_row = {k: v for k, v in row.items() if k not in ("jp", "first_jp", "last_jp")}
        cleaned.append(new_row)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(cleaned, f, ensure_ascii=False, indent=2)
    print(f"Wrote {out_path} ({len(cleaned)} entries)")


def main():
    for path in sorted(glob.glob(os.path.join(TRANS_DIR, "*_work.json"))):
        strip_file(path)


if __name__ == "__main__":
    main()
