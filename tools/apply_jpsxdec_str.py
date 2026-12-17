#!/usr/bin/env python3
"""Apply all 26 ACT01..ACT25 STR frame replacements into a target PS1 BIN in-place via jPSXdec."""

import argparse
import json
import os
import subprocess
import sys

JAR = os.path.abspath("tools/jpsxdec/jpsxdec_v2.1-beta/jpsxdec.jar")
SRC_IDX = "work/source/jpsxdec.idx"
JOBS_JSON = "work/source/str_patch/_jobs.json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", required=True, help="Target .bin path to patch in-place")
    args = ap.parse_args()

    bin_name = os.path.basename(args.bin)
    dst_idx = "work/source/jpsxdec_target.idx"
    idx_txt = open(SRC_IDX, "r", encoding="utf-8").read()
    idx_txt = idx_txt.replace("valken2_en_v0.2.1.bin", bin_name)
    open(dst_idx, "w", encoding="utf-8").write(idx_txt)

    jobs = json.load(open(JOBS_JSON, encoding="utf-8"))
    for i, j in enumerate(jobs, 1):
        print(f"[{i:2d}/{len(jobs)}] Patching {j['name']} (#{j['item']}, {j['count']} frames)...", flush=True)
        cmd = [
            "java", "-jar", JAR,
            "-x", dst_idx,
            "-i", str(j["item"]),
            "-replaceframes", j["xml"],
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if res.returncode != 0:
            print(res.stdout)
            sys.exit(res.returncode)

    print(f"Patched all 26 ACT FMVs into {args.bin} successfully!")


if __name__ == "__main__":
    main()
