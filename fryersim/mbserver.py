"""Minimal dependency-free Modbus/TCP server used as the "virtual PLC".

Implements FC01, FC02, FC03, FC04, FC05, FC06, FC15 and FC16, enough to test
the simulator or any other Modbus client without the M172.
"""
from __future__ import annotations

import socketserver
import struct
import threading

SIZE = 10000


class DataStore:
    def __init__(self, size: int = SIZE):
        self.lock = threading.RLock()
        self.mem = {a: [0] * size for a in ("hr", "ir", "coil", "di")}
        self.size = size
        self.on_write = None  # callback(area, address, values) when a client writes

    def read(self, area: str, address: int, count: int) -> list[int]:
        with self.lock:
            return list(self.mem[area][address:address + count])

    def write(self, area: str, address: int, values: list[int]):
        with self.lock:
            self.mem[area][address:address + len(values)] = [int(v) & 0xFFFF for v in values]


class _Handler(socketserver.BaseRequestHandler):
    def handle(self):
        store: DataStore = self.server.store  # type: ignore[attr-defined]
        sock = self.request
        while True:
            header = self._recv(sock, 7)
            if not header:
                return
            tid, pid, length, unit = struct.unpack(">HHHB", header)
            pdu = self._recv(sock, length - 1)
            if pdu is None:
                return
            resp = self._process(store, pdu)
            sock.sendall(struct.pack(">HHHB", tid, pid, len(resp) + 1, unit) + resp)

    @staticmethod
    def _recv(sock, n):
        buf = b""
        while len(buf) < n:
            try:
                chunk = sock.recv(n - len(buf))
            except OSError:
                return None
            if not chunk:
                return None
            buf += chunk
        return buf

    @staticmethod
    def _process(store: DataStore, pdu: bytes) -> bytes:
        fc = pdu[0]

        def exc(code):
            return bytes([fc | 0x80, code])

        try:
            if fc in (1, 2, 3, 4):
                addr, count = struct.unpack(">HH", pdu[1:5])
                area = {1: "coil", 2: "di", 3: "hr", 4: "ir"}[fc]
                if count < 1 or addr + count > store.size:
                    return exc(2)
                vals = store.read(area, addr, count)
                if fc in (1, 2):
                    nbytes = (count + 7) // 8
                    out = bytearray(nbytes)
                    for i, v in enumerate(vals):
                        if v:
                            out[i // 8] |= 1 << (i % 8)
                    return bytes([fc, nbytes]) + bytes(out)
                return bytes([fc, count * 2]) + b"".join(struct.pack(">H", v) for v in vals)
            if fc == 5:
                addr, val = struct.unpack(">HH", pdu[1:5])
                if addr >= store.size:
                    return exc(2)
                store.write("coil", addr, [1 if val == 0xFF00 else 0])
                if store.on_write:
                    store.on_write("coil", addr, [1 if val == 0xFF00 else 0])
                return pdu[:5]
            if fc == 6:
                addr, val = struct.unpack(">HH", pdu[1:5])
                if addr >= store.size:
                    return exc(2)
                store.write("hr", addr, [val])
                if store.on_write:
                    store.on_write("hr", addr, [val])
                return pdu[:5]
            if fc == 15:
                addr, count, nbytes = struct.unpack(">HHB", pdu[1:6])
                if addr + count > store.size:
                    return exc(2)
                data = pdu[6:6 + nbytes]
                vals = [(data[i // 8] >> (i % 8)) & 1 for i in range(count)]
                store.write("coil", addr, vals)
                if store.on_write:
                    store.on_write("coil", addr, vals)
                return bytes([fc]) + struct.pack(">HH", addr, count)
            if fc == 16:
                addr, count, nbytes = struct.unpack(">HHB", pdu[1:6])
                if addr + count > store.size:
                    return exc(2)
                vals = list(struct.unpack(">" + "H" * count, pdu[6:6 + 2 * count]))
                store.write("hr", addr, vals)
                if store.on_write:
                    store.on_write("hr", addr, vals)
                return bytes([fc]) + struct.pack(">HH", addr, count)
            return exc(1)
        except Exception:  # noqa: BLE001
            return exc(4)


class _Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class ModbusTcpServer:
    def __init__(self, store: DataStore, host: str = "127.0.0.1", port: int = 5020):
        self.store = store
        self.host, self.port = host, port
        self._srv: _Server | None = None
        self._thread: threading.Thread | None = None

    def start(self):
        self._srv = _Server((self.host, self.port), _Handler)
        self._srv.store = self.store  # type: ignore[attr-defined]
        self.port = self._srv.server_address[1]
        self._thread = threading.Thread(target=self._srv.serve_forever, daemon=True, name="mbserver")
        self._thread.start()

    def stop(self):
        if self._srv:
            self._srv.shutdown()
            self._srv.server_close()
            self._srv = None
