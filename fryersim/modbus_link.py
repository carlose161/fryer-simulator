"""Modbus/TCP client to the PLC (pymodbus), working in engineering values."""
from __future__ import annotations

import inspect
import threading

from pymodbus.client import ModbusTcpClient

from .i18n import tr
from .signals import MachineTemplate, Signal

# pymodbus >= 3.10 uses device_id=, older versions slave=
_UNIT_KW = "device_id" if "device_id" in inspect.signature(ModbusTcpClient.read_holding_registers).parameters else "slave"


class ModbusError(Exception):
    pass


class ModbusLink:
    def __init__(self, template: MachineTemplate, host: str, port: int = 502, unit_id: int | None = None,
                 timeout: float = 1.5):
        self.tpl = template
        self.host, self.port = host, port
        self.unit = template.unit_id if unit_id is None else unit_id
        self.client = ModbusTcpClient(host, port=port, timeout=timeout, retries=1)
        self.lock = threading.Lock()
        self.stats = {"ok": 0, "err": 0}
        self.shift = 0  # table address + shift = address sent on the wire

    # ------------------------------------------------------------ connection
    def connect(self) -> bool:
        return bool(self.client.connect())

    def close(self):
        self.client.close()

    @property
    def connected(self) -> bool:
        return bool(getattr(self.client, "connected", False))

    def _kw(self):
        return {_UNIT_KW: self.unit}

    def _check(self, rr, what):
        if rr is None or rr.isError():
            self.stats["err"] += 1
            raise ModbusError(f"{what}: {rr}")
        self.stats["ok"] += 1
        return rr

    # ------------------------------------------------------------ raw
    @staticmethod
    def _where(address: int, wire: int) -> str:
        return str(address) if wire == address else f"{address} (wire {wire})"

    def read_raw(self, area: str, address: int, count: int) -> list[int]:
        wire = address + self.shift
        with self.lock:
            c = self.client
            if area == "hr":
                rr = self._check(c.read_holding_registers(wire, count=count, **self._kw()), f"FC03 {self._where(address, wire)}")
                return list(rr.registers)
            if area == "ir":
                rr = self._check(c.read_input_registers(wire, count=count, **self._kw()), f"FC04 {self._where(address, wire)}")
                return list(rr.registers)
            if area == "coil":
                rr = self._check(c.read_coils(wire, count=count, **self._kw()), f"FC01 {self._where(address, wire)}")
                return [int(b) for b in rr.bits[:count]]
            if area == "di":
                rr = self._check(c.read_discrete_inputs(wire, count=count, **self._kw()), f"FC02 {self._where(address, wire)}")
                return [int(b) for b in rr.bits[:count]]
        raise ValueError(f"Invalid area {area}")

    def write_raw(self, area: str, address: int, values: list[int]):
        wire = address + self.shift
        with self.lock:
            c = self.client
            if area == "hr":
                if len(values) == 1:
                    self._check(c.write_register(wire, int(values[0]), **self._kw()), f"FC06 {self._where(address, wire)}")
                else:
                    self._check(c.write_registers(wire, [int(v) for v in values], **self._kw()), f"FC16 {self._where(address, wire)}")
            elif area == "coil":
                if len(values) == 1:
                    self._check(c.write_coil(wire, bool(values[0]), **self._kw()), f"FC05 {self._where(address, wire)}")
                else:
                    self._check(c.write_coils(wire, [bool(v) for v in values], **self._kw()), f"FC15 {self._where(address, wire)}")
            else:
                raise ModbusError(f"Area {area} is read-only")

    # ------------------------------------------------------------ engineering
    def read_all(self, signals: list[Signal] | None = None) -> dict[str, float | None]:
        out: dict[str, float | None] = {}
        off = self.tpl.address_offset
        for b in self.tpl.blocks(signals):
            try:
                raw = self.read_raw(b.area, b.start + off, b.count)
            except ModbusError:
                for s in b.signals:
                    out[s.tag] = None
                continue
            for s in b.signals:
                i = s.address - b.start
                out[s.tag] = s.decode(raw[i:i + s.words], self.tpl.word_order)
        return out

    def read(self, tag: str) -> float:
        s = self.tpl.get(tag)
        raw = self.read_raw(s.area, s.address + self.tpl.address_offset, s.words)
        return s.decode(raw, self.tpl.word_order)

    def write(self, tag: str, value: float, force: bool = False):
        s = self.tpl.get(tag)
        if not s.writable and not force:
            raise ModbusError(tr("eng.read_only", tag=s.tag, access=s.access, area=s.area))
        self.write_raw(s.area, s.address + self.tpl.address_offset, s.encode(value, self.tpl.word_order))
