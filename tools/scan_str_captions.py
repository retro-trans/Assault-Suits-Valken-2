#!/usr/bin/env python3
"""Extract the burned-in caption region (near end of video) from all ACT01..ACT25 STR FMVs."""

import os
import subprocess
import sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psx_iso import PSXDisc, SECTOR_SIZE

OUT_DIR = "work/source/str_frames/acts"


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    with PSXDisc("Assault Suits Valken 2 (Japan).bin") as disc:
        _, files = disc.list_files()
        acts = [f for f in files if f["path"].endswith(".STR") and "ACT" in f["path"]]
        print(f"Inspecting {len(acts)} ACT STR files...")

        crops = []
        for f in acts:
            name = os.path.basename(f["path"]).replace(".STR", "")
            raw_p = os.path.join(OUT_DIR, f"{name}.str")
            disc.f.seek(f["lba"] * SECTOR_SIZE)
            open(raw_p, "wb").write(disc.f.read(f["sectors"] * SECTOR_SIZE))

            # Probe duration/frames and grab frame at ~75% of the video (where caption is visible)
            # Use ffmpeg to dump frames at 1 fps into a temp pattern and pick the one with brightest bottom strip!
            pat = os.path.join(OUT_DIR, f"{name}_%03d.png")
            subprocess.run(
                ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "psxstr", "-i", raw_p, "-vf", "fps=1", pat],
                check=True,
            )
            os.remove(raw_p)

            frames = sorted(
                os.path.join(OUT_DIR, fn)
                for fn in os.listdir(OUT_DIR)
                if fn.startswith(f"{name}_") and fn.endswith(".png")
            )
            # Find frame with highest mean brightness in bottom 32px strip (y = h-32..h)
            best_img = None
            best_score = -1
            for fp in frames:
                im = Image.open(fp).convert("RGB")
                w, h = im.size
                strip = im.crop((0, h - 32, w, h))
                # Mean luminance of strip
                pixels = list(strip.getdata())
                score = sum(r + g + b for r, g, b in pixels) / max(1, len(pixels))
                if score > best_score:
                    best_score = score
                    best_img = im
            # Clean up individual frames
            for fp in frames:
                os.remove(fp)

            if best_img is not None:
                w, h = best_img.size
                strip = best_img.crop((0, h - 36, w, h))
                crops.append((name, w, h, best_score, strip))
                print(f"  {name:7s}: {w}x{h}  bottom_luma={best_score:5.1f}")

    # Assemble all 26 bottom strips into one crisp readable sheet!
    if crops:
        sw = max(c[1] for c in crops)
        sheet = Image.new("RGB", (sw + 90, len(crops) * 40), (16, 16, 20))
        draw = ImageDraw.Draw(sheet)
        for i, (name, w, h, score, strip) in enumerate(crops):
            y = i * 40
            draw.text((6, y + 12), name, fill=(255, 255, 160))
            sheet.paste(strip, (84, y + 2))
        out_sheet = "work/source/str_frames/all_acts_captions.png"
        sheet.save(out_sheet)
        print(f"Saved {out_sheet} ({len(crops)} strips)")


if __name__ == "__main__":
    main()
