"""Virtual PLC: Modbus/TCP server + machine model.

Behaves like the M172 with the fryer control program loaded, using exactly the same
signal map. Used for:
  * the dashboard "Simulation" mode (no real PLC)
  * testing other clients/SCADA:  python -m fryersim.fakeplc --port 5020
"""
from __future__ import annotations

import argparse
import threading
import time

from .mbserver import DataStore, ModbusTcpServer
from .models import create_model
from .signals import MachineTemplate, load_template


def store_read_values(store: DataStore, tpl: MachineTemplate) -> dict[str, float]:
    out = {}
    for s in tpl.signals:
        raw = store.read(s.area, s.address + tpl.address_offset, s.words)
        out[s.tag] = s.decode(raw, tpl.word_order)
    return out


def store_write_values(store: DataStore, tpl: MachineTemplate, values: dict[str, float]):
    for tag, val in values.items():
        s = tpl.by_tag.get(tag)
        if s is None or val is None:
            continue
        store.write(s.area, s.address + tpl.address_offset, s.encode(val, tpl.word_order))


class FakePLC:
    def __init__(self, template: MachineTemplate, host="127.0.0.1", port=5020, cycle=0.2):
        self.tpl = template
        self.model = create_model(template.model, template)
        self.store = DataStore()
        self.server = ModbusTcpServer(self.store, host, port)
        self.cycle = cycle
        self.speed = 1.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        store_write_values(self.store, template, self.model.initial_values())

    @property
    def port(self):
        return self.server.port

    def start(self):
        self.server.start()
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="fakeplc")
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
        self.server.stop()

    def step(self, dt: float):
        with self.store.lock:
            v = store_read_values(self.store, self.tpl)
            v.update(self.model.process_step(dt, v))
            v.update(self.model.control_step(dt, v))
            # the PLC writes its outputs and clears the pulse commands it has handled
            owned = {s.tag for s in self.tpl.signals if s.owner in ("process", "plc") or s.pulse}
            store_write_values(self.store, self.tpl, {k: v[k] for k in owned if k in v})

    def _loop(self):
        last = time.monotonic()
        while not self._stop.is_set():
            time.sleep(self.cycle)
            now = time.monotonic()
            dt = (now - last) * self.speed
            last = now
            # small internal steps keep the model stable at high speed
            n = max(1, int(dt / 0.5) + 1)
            for _ in range(n):
                self.step(dt / n)


def main():
    ap = argparse.ArgumentParser(description="Modbus/TCP virtual PLC with automatic fryer model")
    ap.add_argument("--template", default="fryer_mb502_m172")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=5020)
    ap.add_argument("--speed", type=float, default=1.0, help="simulation speed factor")
    a = ap.parse_args()
    plc = FakePLC(load_template(a.template), a.host, a.port)
    plc.speed = a.speed
    plc.start()
    print(f"Virtual PLC '{plc.tpl.name}' listening on {a.host}:{plc.port} (Ctrl+C to quit)")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        plc.stop()


if __name__ == "__main__":
    main()
