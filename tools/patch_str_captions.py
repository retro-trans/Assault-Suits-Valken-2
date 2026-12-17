#!/usr/bin/env python3
"""Generate English caption replacement frames and jPSXdec XMLs for all 26 ACT01..ACT25 STR FMVs."""

import os
import re
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psx_iso import PSXDisc, SECTOR_SIZE

IDX_PATH = "work/source/jpsxdec.idx"
BIN_PATH = "work/output/valken2_en_v0.2.1.bin"
WORK_DIR = "work/source/str_patch"

CAPTIONS = {
    "ACT01": ["Jupiter's Moon Ganymede - Training Base"],
    "ACT02": ["Jupiter's Moon Ganymede - Training Base"],
    "ACT03": ["Jupiter's Moon Ganymede", "OPTOF Ganymede Command Base"],
    "ACT04": ["Jupiter Orbit - Resource Mining Plant"],
    "ACT05": ["Jupiter Orbit - Resource Mining Plant"],
    "ACT06": ["Mars's Moon Phobos - Mars Dev. Base"],
    "ACT07": ["Far Side of the Moon - Industrial Colony"],
    "ACT08": ["Far Side of the Moon - Industrial Colony"],
    "ACT09": ["Lunar Surface - Industrial Block"],
    "ACT10": ["Earth - Low Orbit / Upper Atmosphere"],
    "ACT11A": ["Earth - North Pacific / Off Yokosuka"],
    "ACT11B": ["Earth - Japan / OPTOF Yokosuka Base"],
    "ACT12": ["Earth - Japan / OPTOF Yokosuka Base"],
    "ACT13": ["Malay Peninsula - Invader Forward Base"],
    "ACT14": ["Northern Australia - Katherine Supply Base"],
    "ACT15": ["Northern Australia - Katherine Supply Base"],
    "ACT16": ["Northern Australia - Katherine Supply Base"],
    "ACT17": ["Australia - Ayers Rock Fortress"],
    "ACT18": ["Australia - Ayers Rock Fortress"],
    "ACT19": ["Earth Orbit"],
    "ACT20": ["Lunar Surface - Invader Command Base"],
    "ACT21": ["Jupiter's Moon Ganymede", "Low Orbit - Invader Fleet"],
    "ACT22": ["Moon Ganymede - Invader Command Base"],
    "ACT23": ["Moon Ganymede - Low Orbit"],
    "ACT24": ["Moon Ganymede - Low Orbit"],
    "ACT25": ["Unidentified Object"],
}


def parse_jpsxdec_acts():
    acts = []
    for line in open(IDX_PATH, encoding="utf-8"):
        if "ACT" in line and "Type:Video" in line:
            m_num = re.search(r"#:(\d+)", line)
            m_id = re.search(r"ID:([^|]+)", line)
            m_sec = re.search(r"Sectors:(\d+)-(\d+)", line)
            m_fc = re.search(r"Frame Count:(\d+)", line)
            if m_num and m_id and m_sec and m_fc:
                path = m_id.group(1).split("[")[0]
                name = os.path.basename(path).replace(".STR", "")
                if name in CAPTIONS:
                    acts.append(
                        {
                            "item": int(m_num.group(1)),
                            "path": path,
                            "name": name,
                            "start_lba": int(m_sec.group(1)),
                            "end_lba": int(m_sec.group(2)),
                            "frame_count": int(m_fc.group(1)),
                        }
                    )
    return acts


def render_caption_frame(im: Image.Image, lines, peak_luma: int, font1, font2) -> Image.Image:
    out = im.copy()
    draw = ImageDraw.Draw(out)
    # Mask bottom black letterbox bar (y=147..176) to erase Japanese caption cleanly
    draw.rectangle([0, 147, 320, 176], fill=(0, 0, 0))
    c = max(24, min(242, peak_luma))
    color = (c, c, c)
    if len(lines) == 1:
        bbox = draw.textbbox((0, 0), lines[0], font=font1)
        tw = bbox[2] - bbox[0]
        x = max(4, (320 - tw) // 2)
        draw.text((x, 152), lines[0], fill=color, font=font1)
    else:
        for i, line in enumerate(lines):
            bbox = draw.textbbox((0, 0), line, font=font2)
            tw = bbox[2] - bbox[0]
            x = max(4, (320 - tw) // 2)
            y = 148 + i * 13
            draw.text((x, y), line, fill=color, font=font2)
    return out


def main():
    os.makedirs(WORK_DIR, exist_ok=True)
    font1 = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 12)
    font2 = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 11)

    acts = parse_jpsxdec_acts()
    print(f"Parsed {len(acts)} ACT video items from {IDX_PATH}")

    jobs = []
    with PSXDisc(BIN_PATH) as disc:
        _, files = disc.list_files()
        by_path = {f["path"]: f for f in files}

        for act in acts:
            name = act["name"]
            act_dir = os.path.join(WORK_DIR, name)
            os.makedirs(act_dir, exist_ok=True)

            # Dump raw STR and decode all frames with ffmpeg (1-based numbering!)
            f_entry = by_path[act["path"]]
            raw_str = os.path.join(act_dir, f"{name}.str")
            disc.f.seek(f_entry["lba"] * SECTOR_SIZE)
            open(raw_str, "wb").write(disc.f.read(f_entry["sectors"] * SECTOR_SIZE))

            pat = os.path.join(act_dir, "src_%04d.png")
            subprocess.run(
                ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "psxstr", "-i", raw_str, "-fps_mode", "passthrough", pat],
                check=True,
            )
            os.remove(raw_str)

            src_frames = sorted(
                fn for fn in os.listdir(act_dir) if fn.startswith("src_") and fn.endswith(".png")
            )
            replaced = []
            lines = CAPTIONS[name]

            for fn in src_frames:
                frame_num = int(fn[4:8])  # 1-based, matches jPSXdec frame numbers!
                fp = os.path.join(act_dir, fn)
                im = Image.open(fp).convert("RGB")
                # Check caption strip (y=149..173, x=32..288)
                strip = im.crop((32, 149, 288, 173)).convert("L")
                extrema = strip.getextrema()
                peak = extrema[1] if extrema else 0
                os.remove(fp)

                if peak >= 28:
                    # Wait: jPSXdec frame numbers in STR v2 are 0-based or 1-based?
                    # In ACT01.STR header we saw frame_no starts at 1! (frame_num matches STR header!)
                    patched = render_caption_frame(im, lines, peak, font1, font2)
                    out_png = os.path.abspath(os.path.join(act_dir, f"rep_{frame_num:04d}.png"))
                    patched.save(out_png)
                    replaced.append((frame_num, out_png))

            # Write jPSXdec replace-frames XML
            xml_path = os.path.abspath(os.path.join(act_dir, f"{name}_replace.xml"))
            with open(xml_path, "w", encoding="utf-8") as xf:
                xf.write('<?xml version="1.0"?>\n')
                xf.write('<str-replace version="0.3">\n')
                for fnum, png_p in replaced:
                    xf.write(f'  <replace frame="{fnum}">{png_p}</replace>\n')
                xf.write("</str-replace>\n")

            jobs.append({"item": act["item"], "name": name, "xml": xml_path, "count": len(replaced)})
            print(
                f"  {name:7s} (#{act['item']}): {len(src_frames):3d} frames (idx={act['frame_count']:3d}), "
                f"replaced {len(replaced):3d} caption frames"
            )

    # Save job list for batch jPSXdec execution
    import json
    json.dump(jobs, open(os.path.join(WORK_DIR, "_jobs.json"), "w", encoding="utf-8"), indent=2)
    print(f"Prepared {len(jobs)} jPSXdec replacement jobs ({sum(j['count'] for j in jobs)} total frames).")


if __name__ == "__main__":
    main()
