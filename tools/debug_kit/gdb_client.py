"""Minimal PS1 MIPS R3000A GDB Remote Serial Protocol (RSP) client."""

import os
import socket
import struct

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = int(os.environ.get("VALKEN2_GDB_PORT", "3333"))

# MIPS R3000A GDB register indices
REG_NAMES = [
    "zero", "at", "v0", "v1", "a0", "a1", "a2", "a3",
    "t0", "t1", "t2", "t3", "t4", "t5", "t6", "t7",
    "s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7",
    "t8", "t9", "k0", "k1", "gp", "sp", "fp", "ra",
    "sr", "lo", "hi", "bad", "cause", "pc",
]
REG_INDEX = {name: i for i, name in enumerate(REG_NAMES)}


class GDBClient:
    def __init__(self, host=DEFAULT_HOST, port=DEFAULT_PORT, timeout=5.0):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.sock = None

    def connect(self):
        self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        self.sock.settimeout(self.timeout)
        # Interrupt target on attach
        self.sock.sendall(b"\x03")
        self._recv_packet(ignore_timeout=True)

    def close(self, resume=True):
        if self.sock:
            if resume:
                try:
                    self.send_cmd("c", wait_reply=False)
                except OSError:
                    pass
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *args):
        self.close(resume=True)

    @staticmethod
    def _checksum(payload: str) -> str:
        return f"{sum(payload.encode('ascii')) & 0xFF:02x}"

    def send_cmd(self, payload: str, wait_reply=True) -> str:
        pkt = f"${payload}#{self._checksum(payload)}".encode("ascii")
        self.sock.sendall(pkt)
        if not wait_reply:
            return ""
        return self._recv_packet()

    def _recv_packet(self, ignore_timeout=False) -> str:
        buf = bytearray()
        try:
            while True:
                b = self.sock.recv(1)
                if not b:
                    break
                if b == b"$":
                    buf.clear()
                    while True:
                        c = self.sock.recv(1)
                        if not c or c == b"#":
                            break
                        buf.extend(c)
                    self.sock.recv(2)  # checksum
                    self.sock.sendall(b"+")
                    return buf.decode("ascii", errors="replace")
        except socket.timeout:
            if ignore_timeout:
                return ""
            raise
        return ""

    def read_mem(self, addr: int, size: int, chunk_size: int = 512) -> bytes:
        out = bytearray()
        cur = addr
        rem = size
        while rem > 0:
            take = min(rem, chunk_size)
            rep = self.send_cmd(f"m{cur:x},{take:x}")
            if rep.startswith("E"):
                raise RuntimeError(f"GDB read_mem error {rep} at 0x{cur:08X}")
            out.extend(bytes.fromhex(rep))
            cur += take
            rem -= take
        return bytes(out)

    def write_mem(self, addr: int, data: bytes, chunk_size: int = 256):
        cur = addr
        pos = 0
        while pos < len(data):
            chunk = data[pos : pos + chunk_size]
            rep = self.send_cmd(f"M{cur:x},{len(chunk):x}:{chunk.hex()}")
            if rep != "OK":
                raise RuntimeError(f"GDB write_mem error {rep} at 0x{cur:08X}")
            cur += len(chunk)
            pos += len(chunk)

    def read_regs(self) -> dict:
        rep = self.send_cmd("g")
        raw = bytes.fromhex(rep)
        regs = {}
        for i, name in enumerate(REG_NAMES):
            if (i + 1) * 4 <= len(raw):
                regs[name] = struct.unpack_from("<I", raw, i * 4)[0]
        return regs

    def write_reg(self, name: str, val: int):
        idx = REG_INDEX[name]
        val_hex = struct.pack("<I", val & 0xFFFFFFFF).hex()
        rep = self.send_cmd(f"P{idx:x}={val_hex}")
        if rep != "OK":
            raise RuntimeError(f"GDB write_reg({name}) failed: {rep}")

    def set_bp(self, addr: int):
        rep = self.send_cmd(f"Z0,{addr:x},4")
        if rep != "OK":
            raise RuntimeError(f"GDB set_bp(0x{addr:08X}) failed: {rep}")

    def clear_bp(self, addr: int):
        self.send_cmd(f"z0,{addr:x},4")

    def cont_and_wait(self) -> str:
        return self.send_cmd("c", wait_reply=True)

    def halt(self):
        self.sock.sendall(b"\x03")
        return self._recv_packet(ignore_timeout=True)
