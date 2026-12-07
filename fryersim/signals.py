"""Signal standard: template loading, Modbus encoding and block grouping."""
from __future__ import annotations

import csv
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .i18n import pick, tr

AREAS = ("hr", "ir", "coil", "di")
WORDS = {"INT16": 1, "UINT16": 1, "INT32": 2, "UINT32": 2, "FLOAT32": 2, "BOOL": 1}
TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


class Signal:
    """One variable of the signal standard. Text fields (name, group, enum labels) may be
    {en, fr, es} dicts; the properties return the current language."""

    def __init__(self, tag: str, name, area: str, address: int, type: str = "INT16", scale: float = 1.0,
                 offset: float = 0.0, unit: str = "", access: str = "R", owner: str = "plc", group: str = "general",
                 min: float | None = None, max: float | None = None, default: float | None = None,
                 enum: dict | None = None, alarm: bool = False, pulse: bool = False, group_label=None):
        self.tag = tag.upper()
        self._name = name
        self.area = area.lower()
        self.address = int(address)
        self.type = type.upper()
        self.scale, self.offset = float(scale), float(offset)
        self.unit = unit
        self.access = access.upper()
        self.owner = owner
        self.group_id = group
        self._group = group_label or group
        self.min, self.max, self.default = min, max, default
        self.alarm = bool(alarm)
        self.pulse = bool(pulse)  # command the PLC writes back to 0 once handled
        self._enum = {int(k): v for k, v in (enum or {}).items()}
        if self.area not in AREAS:
            raise ValueError(f"{self.tag}: invalid area '{self.area}' (use {AREAS})")
        if self.type not in WORDS:
            raise ValueError(f"{self.tag}: invalid type '{self.type}'")
        if self.area in ("coil", "di"):
            self.type = "BOOL"

    @property
    def name(self) -> str:
        return pick(self._name)

    @property
    def group(self) -> str:
        return pick(self._group)

    @property
    def enum(self) -> dict[int, str]:
        return {k: pick(v) for k, v in self._enum.items()}

    def _enum_lookup(self, text: str):
        """Accepts an enum label in any language."""
        t = text.strip().lower()
        for k, v in self._enum.items():
            labels = v.values() if isinstance(v, dict) else [v]
            if any(str(lab).lower() == t for lab in labels):
                return k
        return None

    # ------------------------------------------------------------------
    @property
    def is_bool(self) -> bool:
        return self.type == "BOOL"

    @property
    def words(self) -> int:
        return WORDS[self.type]

    @property
    def writable(self) -> bool:
        return self.access == "RW" and self.area in ("hr", "coil")

    def fmt(self, value: Any) -> str:
        """Text used to display the value."""
        if value is None:
            return "---"
        if self.is_bool:
            return "ON" if value else "OFF"
        if self.enum:
            return f"{self.enum.get(int(value), '?')} ({int(value)})"
        if self.tag == "ALARM_WORD":
            return f"0x{int(value):04X}"
        if self.unit == "s" and self.scale == 1:
            v = int(value)
            return f"{v} s ({v // 60}:{v % 60:02d})"
        decimals = 0 if self.scale >= 1 and float(self.scale).is_integer() else 1
        return f"{value:.{decimals}f} {self.unit}".strip()

    def parse(self, text: str) -> float:
        """Converts user input (number, ON/OFF or enum label in any language)."""
        t = str(text).strip()
        if self.is_bool:
            if t.upper() in ("1", "ON", "TRUE", "YES", "SI", "SÍ", "OUI", "START", "MARCHA", "MARCHE"):
                return 1
            if t.upper() in ("0", "OFF", "FALSE", "NO", "NON", "STOP", "PARO", "ARRET", "ARRÊT"):
                return 0
            raise ValueError(tr("sig.bad_bool", v=text))
        if self._enum:
            k = self._enum_lookup(t)
            if k is not None:
                return k
        v = float(t.replace(",", "."))
        if self.min is not None and v < self.min:
            raise ValueError(tr("sig.below_min", tag=self.tag, v=v, lim=self.min))
        if self.max is not None and v > self.max:
            raise ValueError(tr("sig.above_max", tag=self.tag, v=v, lim=self.max))
        return v

    # ------------------------------------------------------------------
    def decode(self, raw: list[int], word_order: str = "big") -> float:
        """raw: list of 16-bit registers (or [0/1] for bits)."""
        if self.is_bool:
            return 1 if raw[0] else 0
        regs = list(raw[: self.words])
        if self.words == 2 and word_order == "little":
            regs.reverse()
        data = b"".join(struct.pack(">H", r & 0xFFFF) for r in regs)
        fmt = {"INT16": ">h", "UINT16": ">H", "INT32": ">i", "UINT32": ">I", "FLOAT32": ">f"}[self.type]
        value = struct.unpack(fmt, data)[0]
        return value * self.scale + self.offset

    def encode(self, value: float, word_order: str = "big") -> list[int]:
        if self.is_bool:
            return [1 if value else 0]
        raw = (float(value) - self.offset) / self.scale
        if self.type == "FLOAT32":
            data = struct.pack(">f", raw)
        else:
            lo, hi = {"INT16": (-32768, 32767), "UINT16": (0, 65535),
                      "INT32": (-2**31, 2**31 - 1), "UINT32": (0, 2**32 - 1)}[self.type]
            raw_i = max(lo, min(hi, int(round(raw))))
            fmt = {"INT16": ">h", "UINT16": ">H", "INT32": ">i", "UINT32": ">I"}[self.type]
            data = struct.pack(fmt, raw_i)
        regs = [struct.unpack(">H", data[i:i + 2])[0] for i in range(0, len(data), 2)]
        if self.words == 2 and word_order == "little":
            regs.reverse()
        return regs


@dataclass
class Block:
    """Contiguous address range read with a single request."""
    area: str
    start: int
    count: int
    signals: list[Signal]


class MachineTemplate:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        data = yaml.safe_load(self.path.read_text(encoding="utf-8"))
        self.machine: dict = data.get("machine", {})
        mb = data.get("modbus", {})
        self.unit_id: int = int(mb.get("unit_id", 1))
        self.address_offset: int = int(mb.get("address_offset", 0))
        # added to every address on the wire to a real PLC (not the internal virtual PLC):
        # -1 when the PLC numbers its table from 1 (Modbus protocol address = table address - 1)
        self.plc_address_shift: int = int(mb.get("plc_address_shift", 0))
        self.word_order: str = mb.get("word_order", "big")
        self.max_block: int = int(mb.get("max_block", 100))
        self.default_trend: list[str] = list(data.get("default_trend", []))
        self.group_labels: dict = data.get("groups", {})
        self.signals: list[Signal] = [Signal(**s, group_label=self.group_labels.get(s.get("group")))
                                      for s in data.get("signals", [])]
        self.by_tag: dict[str, Signal] = {}
        for s in self.signals:
            if s.tag in self.by_tag:
                raise ValueError(f"Duplicate tag: {s.tag}")
            self.by_tag[s.tag] = s
        self._check_overlaps()

    @property
    def id(self) -> str:
        return self.machine.get("id", self.path.stem)

    @property
    def name(self) -> str:
        return pick(self.machine.get("name", self.id))

    @property
    def model(self) -> str:
        return self.machine.get("model", self.id)

    def get(self, tag: str) -> Signal:
        key = tag.upper()
        if key not in self.by_tag:
            raise KeyError(tr("sig.unknown_tag", tag=tag))
        return self.by_tag[key]

    def groups(self) -> dict[str, list[Signal]]:
        out: dict[str, list[Signal]] = {}
        for s in self.signals:
            out.setdefault(s.group, []).append(s)
        return out

    def _check_overlaps(self):
        used: dict[tuple[str, int], str] = {}
        for s in self.signals:
            for i in range(s.words):
                key = (s.area, s.address + i)
                if key in used:
                    raise ValueError(f"{s.tag} overlaps {used[key]} at {s.area}:{s.address + i}")
                used[key] = s.tag

    def blocks(self, signals: list[Signal] | None = None) -> list[Block]:
        """Groups contiguous signals (no gaps) to read them with few requests.
        Gaps are never read, so the PLC does not raise exceptions for unmapped addresses."""
        sigs = sorted(signals or self.signals, key=lambda s: (s.area, s.address))
        blocks: list[Block] = []
        for s in sigs:
            b = blocks[-1] if blocks else None
            limit = self.max_block if s.area in ("hr", "ir") else self.max_block * 16
            if b and b.area == s.area and s.address == b.start + b.count and b.count + s.words <= limit:
                b.count += s.words
                b.signals.append(s)
            else:
                blocks.append(Block(s.area, s.address, s.words, [s]))
        return blocks

    def export_csv(self, path: str | Path):
        """Modbus map table for the PLC programmer."""
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["Tag", "Description", "Area", "Address", "Type", "Scale", "Unit",
                        "Access", "Owner", "Group", "Min", "Max", "Default", "Enumeration"])
            for s in self.signals:
                w.writerow([s.tag, s.name, s.area.upper(), s.address + self.address_offset, s.type,
                            s.scale, s.unit, s.access, s.owner, s.group,
                            "" if s.min is None else s.min, "" if s.max is None else s.max,
                            "" if s.default is None else s.default,
                            ", ".join(f"{k}={v}" for k, v in s.enum.items())])


def list_templates() -> list[Path]:
    return sorted(TEMPLATES_DIR.glob("*.yaml"))


def load_template(name_or_path: str | Path) -> MachineTemplate:
    p = Path(name_or_path)
    if not p.exists():
        p = TEMPLATES_DIR / f"{name_or_path}.yaml"
    return MachineTemplate(p)
