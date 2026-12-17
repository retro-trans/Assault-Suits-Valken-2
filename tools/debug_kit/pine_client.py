"""PINE IPC client for DuckStation (memory read/write, pause/resume, savestate control)."""

import os
import socket
import struct

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = int(os.environ.get("VALKEN2_PINE_PORT", "28012"))

# PINE opcodes
OP_READ8 = 0x00
OP_READ16 = 0x01
OP_READ32 = 0x02
OP_READ64 = 0x03
OP_WRITE8 = 0x04
OP_WRITE16 = 0x05
OP_WRITE32 = 0x06
OP_WRITE64 = 0x07
OP_VERSION = 0x08
OP_SAVESTATE = 0x09
OP_LOADSTATE = 0x0A
OP_TITLE = 0x0B
OP_ID = 0x0C
OP_UUID = 0x0D
OP_GAME_VERSION = 0x0E
OP_STATUS = 0x0F


class PINEClient:
    def __init__(self, host=DEFAULT_HOST, port=DEFAULT_PORT, timeout=3.0):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.sock = None

    def connect(self):
        self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        self.sock.settimeout(self.timeout)

    def close(self):
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *args):
        self.close()

    def _call(self, payload: bytes) -> bytes:
        pkt = struct.pack("<I", len(payload) + 4) + payload
        self.sock.sendall(pkt)
        hdr = self._recv_exact(5)
        total_len, status = struct.unpack("<IB", hdr)
        if status != 0:
            raise RuntimeError(f"PINE IPC error status={status}")
        body_len = total_len - 5
        return self._recv_exact(body_len) if body_len > 0 else b""

    def _recv_exact(self, n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("PINE connection closed")
            buf.extend(chunk)
        return bytes(buf)

    def read32(self, addr: int) -> int:
        rep = self._call(struct.pack("<BI", OP_READ32, addr & 0x1FFFFFFF))
        return struct.unpack("<I", rep)[0]

    def write32(self, addr: int, val: int):
        self._call(struct.pack("<BII", OP_WRITE32, addr & 0x1FFFFFFF, val & 0xFFFFFFFF))

    def read_mem(self, addr: int, size: int) -> bytes:
        # Batch 32-bit reads in one PINE packet for speed
        aligned_size = (size + 3) & ~3
        payload = bytearray()
        for off in range(0, aligned_size, 4):
            payload.extend(struct.pack("<BI", OP_READ32, (addr + off) & 0x1FFFFFFF))
        rep = self._call(bytes(payload))
        return rep[:size]

    def write_mem(self, addr: int, data: bytes):
        payload = bytearray()
        i = 0
        n = len(data)
        while i + 4 <= n:
            w = struct.unpack_from("<I", data, i)[0]
            payload.extend(struct.pack("<BII", OP_WRITE32, (addr + i) & 0x1FFFFFFF, w))
            i += 4
        while i < n:
            payload.extend(struct.pack("<BIB", OP_WRITE8, (addr + i) & 0x1FFFFFFF, data[i]))
            i += 1
        self._call(bytes(payload))

    def save_state(self, slot: int):
        self._call(struct.pack("<BB", OP_SAVESTATE, slot))

    def load_state(self, slot: int):
        self._call(struct.pack("<BB", OP_LOADSTATE, slot))

    def status(self) -> int:
        rep = self._call(struct.pack("<B", OP_STATUS))
        return struct.unpack("<I", rep)[0]
