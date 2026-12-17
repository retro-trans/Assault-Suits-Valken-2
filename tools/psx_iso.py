#!/usr/bin/env python3
"""PS1 MODE2/2352 ISO9660 disc inspector and extractor for Assault Suits Valken 2."""

import argparse
import json
import os
import struct
import sys

SECTOR_SIZE = 2352
USER_DATA_OFFSET = 24  # 12 sync + 4 header + 8 subheader (MODE2 Form 1)
USER_DATA_SIZE = 2048


class PSXDisc:
    def __init__(self, bin_path):
        self.bin_path = bin_path
        self.f = open(bin_path, "rb")
        self.f.seek(0, os.SEEK_END)
        self.file_size = self.f.tell()
        self.total_sectors = self.file_size // SECTOR_SIZE

    def close(self):
        self.f.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def read_sector_raw(self, lba):
        self.f.seek(lba * SECTOR_SIZE)
        return self.f.read(SECTOR_SIZE)

    def read_sector_data(self, lba):
        raw = self.read_sector_raw(lba)
        return raw[USER_DATA_OFFSET : USER_DATA_OFFSET + USER_DATA_SIZE]

    def read_file_bytes(self, lba, size):
        out = bytearray()
        remaining = size
        cur_lba = lba
        while remaining > 0:
            chunk = self.read_sector_data(cur_lba)
            take = min(remaining, USER_DATA_SIZE)
            out.extend(chunk[:take])
            remaining -= take
            cur_lba += 1
        return bytes(out)

    def parse_pvd(self):
        pvd = self.read_sector_data(16)
        assert pvd[0] == 1 and pvd[1:6] == b"CD001", "Not a valid ISO9660 PVD"
        vol_id = pvd[40:72].decode("ascii", errors="replace").strip()
        vol_space_size = struct.unpack_from("<I", pvd, 80)[0]
        root_rec = pvd[156 : 156 + 34]
        root_lba = struct.unpack_from("<I", root_rec, 2)[0]
        root_size = struct.unpack_from("<I", root_rec, 10)[0]
        return {
            "volume_id": vol_id,
            "volume_space_size": vol_space_size,
            "root_lba": root_lba,
            "root_size": root_size,
        }

    def list_files(self):
        pvd = self.parse_pvd()
        files = []
        self._walk_dir(pvd["root_lba"], pvd["root_size"], "", files)
        files.sort(key=lambda x: x["lba"])
        return pvd, files

    def _walk_dir(self, dir_lba, dir_size, prefix, files):
        data = self.read_file_bytes(dir_lba, dir_size)
        pos = 0
        while pos < len(data):
            rec_len = data[pos]
            if rec_len == 0:
                # Advance to next 2048-byte sector boundary
                pos = ((pos // USER_DATA_SIZE) + 1) * USER_DATA_SIZE
                continue
            lba = struct.unpack_from("<I", data, pos + 2)[0]
            size = struct.unpack_from("<I", data, pos + 10)[0]
            flags = data[pos + 25]
            name_len = data[pos + 32]
            raw_name = data[pos + 33 : pos + 33 + name_len]
            # Check XA System Use area if present
            su_offset = 33 + name_len + (1 if name_len % 2 == 0 else 0)
            xa_attr = None
            if su_offset + 14 <= rec_len:
                su = data[pos + su_offset : pos + rec_len]
                if len(su) >= 8 and su[6:8] == b"XA":
                    xa_attr = struct.unpack_from(">H", su, 4)[0]

            pos += rec_len
            if raw_name in (b"\x00", b"\x01"):
                continue
            name = raw_name.decode("ascii", errors="replace").split(";")[0]
            full_path = f"{prefix}/{name}" if prefix else name
            if flags & 0x02:
                self._walk_dir(lba, size, full_path, files)
            else:
                # Check subheader of first sector to detect Form 2 (XA/STR)
                raw0 = self.read_sector_raw(lba)
                submode = raw0[18]
                is_form2 = bool(submode & 0x20)
                files.append(
                    {
                        "path": full_path,
                        "lba": lba,
                        "size": size,
                        "sectors": (size + USER_DATA_SIZE - 1) // USER_DATA_SIZE,
                        "xa_attr": xa_attr,
                        "is_form2": is_form2,
                    }
                )


def main():
    ap = argparse.ArgumentParser(description="Inspect/extract PS1 BIN image")
    ap.add_argument("bin_path", help="Path to .bin file")
    ap.add_argument("--extract", help="Output directory to extract Form 1 files")
    ap.add_argument("--json", help="Write file table JSON to path")
    args = ap.parse_args()

    with PSXDisc(args.bin_path) as disc:
        pvd, files = disc.list_files()
        print(f"Volume ID: {pvd['volume_id']}")
        print(f"Total sectors in BIN: {disc.total_sectors} (PVD: {pvd['volume_space_size']})")
        print(f"Files found: {len(files)}")
        print(f"{'LBA':>8}  {'Size':>10}  {'Sec':>6}  {'Form2':>5}  Path")
        print("-" * 70)
        for entry in files:
            f2 = "XA/F2" if entry["is_form2"] else ""
            print(
                f"{entry['lba']:8d}  {entry['size']:10d}  {entry['sectors']:6d}  {f2:>5}  {entry['path']}"
            )

        if args.json:
            os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
            with open(args.json, "w", encoding="utf-8") as jf:
                json.dump({"pvd": pvd, "files": files}, jf, indent=2)

        if args.extract:
            os.makedirs(args.extract, exist_ok=True)
            for entry in files:
                if entry["is_form2"]:
                    continue
                out_path = os.path.join(args.extract, *entry["path"].split("/"))
                os.makedirs(os.path.dirname(out_path), exist_ok=True)
                data = disc.read_file_bytes(entry["lba"], entry["size"])
                with open(out_path, "wb") as of:
                    of.write(data)
            print(f"\nExtracted non-Form2 files to {args.extract}")


if __name__ == "__main__":
    main()
