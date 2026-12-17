#!/usr/bin/env python3
"""Inspect all 35 PS1 STR FMVs and extract their XA ADPCM audio tracks to WAV via ffmpeg."""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from psx_iso import PSXDisc, SECTOR_SIZE

BIN_PATH = "Assault Suits Valken 2 (Japan).bin"
OUT_DIR = "work/source/str_audio"


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    with PSXDisc(BIN_PATH) as disc:
        _, files = disc.list_files()
        strs = [f for f in files if f["path"].endswith(".STR")]
        print(f"Total STR files: {len(strs)}")
        extracted = 0
        for f in strs:
            aud_secs = 0
            vid_secs = 0
            for s in range(min(f["sectors"], 200)):
                raw = disc.read_sector_raw(f["lba"] + s)
                submode = raw[18]
                if submode & 0x04:
                    aud_secs += 1
                elif submode & 0x08:
                    vid_secs += 1
            safe_name = f["path"].replace("/", "_").replace(".STR", "")
            print(f"  {f['path']:20s}: secs={f['sectors']:5d}  vid={vid_secs:3d}  aud={aud_secs:3d}")
            if aud_secs > 0:
                wav_path = os.path.join(OUT_DIR, f"{safe_name}.wav")
                if not os.path.exists(wav_path):
                    # Stream raw MODE2/2352 sectors directly into ffmpeg psxstr demuxer!
                    proc = subprocess.Popen(
                        [
                            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                            "-f", "psxstr", "-i", "pipe:0",
                            "-vn", "-ac", "1", "-ar", "16000", wav_path,
                        ],
                        stdin=subprocess.PIPE,
                    )
                    disc.f.seek(f["lba"] * SECTOR_SIZE)
                    rem = f["sectors"]
                    while rem > 0:
                        take = min(rem, 512)
                        proc.stdin.write(disc.f.read(take * SECTOR_SIZE))
                        rem -= take
                    proc.stdin.close()
                    proc.wait()
                extracted += 1
        print(f"Extracted {extracted} WAV files to {OUT_DIR}")


if __name__ == "__main__":
    main()
