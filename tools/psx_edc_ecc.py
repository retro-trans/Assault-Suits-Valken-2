#!/usr/bin/env python3
"""Yellow Book / ECMA-130 Mode 2 Form 1 EDC and ECC (P/Q parity) calculator for PS1."""

import struct

# Build EDC CRC-32 table (polynomial 0xD8018001, reflected)
_EDC_LUT = []
for _i in range(256):
    _edc = _i
    for _ in range(8):
        _edc = (_edc >> 1) ^ (0xD8018001 if (_edc & 1) else 0)
    _EDC_LUT.append(_edc)

# Build GF(2^8) tables for ECC (primitive polynomial x^8 + x^4 + x^3 + x^2 + 1 = 0x11D)
_ECC_F_LUT = [0] * 256
_ECC_B_LUT = [0] * 256
for _i in range(256):
    _j = (_i << 1) ^ (0x11D if (_i & 0x80) else 0)
    _ECC_F_LUT[_i] = _j
    _ECC_B_LUT[_i ^ _j] = _i


def compute_edc(data: bytes) -> int:
    edc = 0
    lut = _EDC_LUT
    for b in data:
        edc = (edc >> 8) ^ lut[(edc ^ b) & 0xFF]
    return edc


def _ecc_write_pq(src: bytearray, major_count: int, minor_count: int, major_mult: int, minor_inc: int, dest_off: int):
    size = major_count * minor_count
    f_lut = _ECC_F_LUT
    b_lut = _ECC_B_LUT
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        ecc_a = 0
        ecc_b = 0
        for _ in range(minor_count):
            temp = src[0x0C + index]
            index += minor_inc
            if index >= size:
                index -= size
            ecc_a ^= temp
            ecc_b ^= temp
            ecc_a = f_lut[ecc_a]
        ecc_a = b_lut[f_lut[ecc_a] ^ ecc_b]
        src[dest_off + major] = ecc_a
        src[dest_off + major + major_count] = ecc_a ^ ecc_b


def rebuild_mode2_form1_sector(orig_raw_sector: bytes, new_user_data: bytes) -> bytes:
    """Replace 2048-byte user data in a MODE2/2352 Form 1 sector and recompute EDC + ECC."""
    assert len(orig_raw_sector) == 2352
    assert len(new_user_data) == 2048
    sec = bytearray(orig_raw_sector)
    sec[0x18:0x818] = new_user_data

    # EDC over subheader + user data (0x10..0x818 = 2056 bytes)
    edc = compute_edc(sec[0x10:0x818])
    struct.pack_into("<I", sec, 0x818, edc)

    # Mode 2 Form 1 ECC zeroes the 4-byte MSF header (0x0C..0x0F) during P/Q calculation
    saved_hdr = bytes(sec[0x0C:0x10])
    sec[0x0C:0x10] = b"\x00\x00\x00\x00"
    _ecc_write_pq(sec, 86, 24, 2, 86, 0x81C)     # P-parity (172 bytes)
    _ecc_write_pq(sec, 52, 43, 86, 88, 0x8C8)    # Q-parity (104 bytes)
    sec[0x0C:0x10] = saved_hdr
    return bytes(sec)


def self_test(bin_path: str):
    """Verify bit-exact EDC + ECC match against real sectors from the PS1 BIN image."""
    with open(bin_path, "rb") as f:
        for lba in (16, 23, 24, 284, 302, 14984):
            f.seek(lba * 2352)
            raw = f.read(2352)
            rebuilt = rebuild_mode2_form1_sector(raw, raw[0x18:0x818])
            assert rebuilt == raw, f"EDC/ECC mismatch at LBA {lba}!"
    print("EDC/ECC self-test PASSED bit-for-bit on 6 real disc sectors!")


if __name__ == "__main__":
    self_test("Assault Suits Valken 2 (Japan).bin")
