#!/usr/bin/env python3
"""Generate labeled 5x6 contact sheets for all decoded TIM textures in work/source/tims."""

import json
import os
from PIL import Image, ImageDraw

TIM_DIR = "work/source/tims"


def main():
    manifest = json.load(open(os.path.join(TIM_DIR, "_manifest.json"), encoding="utf-8"))
    cell_w, cell_h = 260, 200
    cols, rows = 5, 6
    per_sheet = cols * rows

    for s_idx in range(0, len(manifest), per_sheet):
        batch = manifest[s_idx : s_idx + per_sheet]
        sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (24, 24, 28))
        draw = ImageDraw.Draw(sheet)
        for i, item in enumerate(batch):
            r, c = divmod(i, cols)
            x0, y0 = c * cell_w, r * cell_h
            im = Image.open(os.path.join(TIM_DIR, item["png"])).convert("RGBA")
            im.thumbnail((cell_w - 8, cell_h - 24))
            bg = Image.new("RGBA", im.size, (40, 40, 48, 255))
            bg.alpha_composite(im)
            sheet.paste(bg.convert("RGB"), (x0 + 4, y0 + 20))
            lz = " LZ" if item["lzss"] else ""
            lbl = f"{item['index']:04d} {item['width']}x{item['height']} {item['bpp']}b{lz}"
            draw.text((x0 + 4, y0 + 4), lbl, fill=(255, 255, 180))
        out_p = os.path.join(TIM_DIR, f"sheet_{s_idx // per_sheet}.png")
        sheet.save(out_p)
        print(f"Saved {out_p} ({len(batch)} items)")


if __name__ == "__main__":
    main()
