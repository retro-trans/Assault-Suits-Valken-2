#!/usr/bin/env python3
"""Transcribe all 34 extracted PS1 STR FMV audio tracks using portable whisper.cpp."""

import glob
import json
import os
import subprocess
import sys

WAV_DIR = "work/source/str_audio"
OUT_DIR = "work/source/fmv_transcripts"
MODEL_PATH = "tools/whisper/ggml-small.bin"


def find_whisper_cli():
    for root, _, files in os.walk("tools/whisper"):
        for fn in ("whisper-cli.exe", "main.exe"):
            if fn in files:
                return os.path.join(root, fn)
    raise FileNotFoundError("whisper-cli.exe not found under tools/whisper/")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    cli = find_whisper_cli()
    wavs = sorted(glob.glob(os.path.join(WAV_DIR, "*.wav")))
    print(f"Found {len(wavs)} WAV files; using {cli} + {MODEL_PATH}")

    summary = []
    for i, wav in enumerate(wavs, 1):
        base = os.path.splitext(os.path.basename(wav))[0]
        out_prefix = os.path.join(OUT_DIR, base)
        json_path = out_prefix + ".json"
        if not os.path.isfile(json_path):
            cmd = [
                cli,
                "-m", MODEL_PATH,
                "-l", "ja",
                "-f", wav,
                "-of", out_prefix,
                "-osrt",
                "-oj",
                "-t", str(min(8, os.cpu_count() or 4)),
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        data = json.load(open(json_path, encoding="utf-8"))
        segs = data.get("transcription", [])
        text = " ".join(s.get("text", "").strip() for s in segs).strip()
        summary.append({"file": base, "segments": len(segs), "jp_text": text})
        print(f"  [{i:2d}/{len(wavs)}] {base:20s}: {len(segs):3d} segments")

    with open(os.path.join(OUT_DIR, "_all_transcripts_jp.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"Saved all {len(summary)} Japanese FMV transcripts to {OUT_DIR}/_all_transcripts_jp.json")


if __name__ == "__main__":
    main()
