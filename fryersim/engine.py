"""Communication engine: polling loop, write queue, operating modes and history."""
from __future__ import annotations

import queue
import threading
import time
from collections import deque
from typing import Callable

from .fakeplc import FakePLC
from .modbus_link import ModbusError, ModbusLink
from .models import create_model
from .signals import MachineTemplate
from .i18n import tr

MODES = ("sim", "plc", "hil")


def mode_label(mode: str) -> str:
    return tr(f"mode.{mode}")


class Engine:
    def __init__(self, template: MachineTemplate, history_seconds: int = 3600):
        self.tpl = template
        self.mode = "sim"
        self.period = 0.5
        self.values: dict[str, float | None] = {s.tag: None for s in template.signals}
        self.history: dict[str, deque] = {s.tag: deque(maxlen=int(history_seconds / 0.25)) for s in template.signals}
        self.t0 = time.time()
        self.link: ModbusLink | None = None
        self.fakeplc: FakePLC | None = None
        self.model = None  # local process model in HIL mode
        self._writes: queue.Queue = queue.Queue()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.running = False
        self._hb = 0
        # callbacks (connected by the GUI)
        self.on_values: Callable[[dict, float], None] = lambda v, t: None
        self.on_status: Callable[[str, bool], None] = lambda msg, ok: None
        self.on_log: Callable[[str], None] = lambda msg: None

    # ------------------------------------------------------------ lifecycle
    def start(self, mode: str = "sim", host: str = "127.0.0.1", port: int = 502, unit_id: int | None = None,
              period: float = 0.5):
        self.stop()
        self.mode, self.period = mode, max(0.1, period)
        if mode == "sim":
            self.fakeplc = FakePLC(self.tpl, "127.0.0.1", 0)  # any free port
            self.fakeplc.start()
            host, port = "127.0.0.1", self.fakeplc.port
            unit_id = self.tpl.unit_id
        if mode == "hil":
            self.model = create_model(self.tpl.model, self.tpl)
        self.link = ModbusLink(self.tpl, host, port, unit_id)
        if mode != "sim":
            self.link.shift = self.tpl.plc_address_shift
        if not self.link.connect():
            self.on_status(tr("eng.no_conn", addr=f"{host}:{port}"), False)
            self.on_log(tr("eng.cant_connect", addr=f"{host}:{port}"))
            self.stop()
            return False
        self.on_log(tr("eng.connected_log", addr=f"{host}:{port}", unit=self.link.unit, mode=mode_label(mode)))
        self.on_status(tr("eng.connected", addr=f"{host}:{port}", mode=mode_label(mode)), True)
        self._stop.clear()
        self.running = True
        self._thread = threading.Thread(target=self._loop, daemon=True, name="engine")
        self._thread.start()
        return True

    def stop(self):
        self._stop.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=3)
        self._thread = None
        if self.link:
            self.link.close()
            self.link = None
        if self.fakeplc:
            self.fakeplc.stop()
            self.fakeplc = None
        if self.running:
            self.on_status(tr("eng.disconnected"), False)
        self.running = False

    # ------------------------------------------------------------ API
    def write(self, tag: str, value: float, force: bool = False):
        """Queues a write (executed in the communication thread)."""
        self._writes.put(("tag", tag, value, force))

    def write_now(self, tag: str, value: float, force: bool = False):
        if not self.link:
            raise ModbusError(tr("eng.not_connected"))
        self.link.write(tag, value, force)

    def read_now(self, tag: str) -> float:
        if not self.link:
            raise ModbusError(tr("eng.not_connected"))
        return self.link.read(tag)

    @property
    def sim_model(self):
        """Model where faults/parameters can be injected (sim or hil)."""
        if self.fakeplc:
            return self.fakeplc.model
        return self.model

    # ------------------------------------------------------------ thread
    def _loop(self):
        last = time.monotonic()
        last_hb = 0.0
        fails = 0
        while not self._stop.is_set():
            t_cycle = time.monotonic()
            try:
                self._flush_writes()
                if self.mode == "hil" and self.model is not None:
                    dt = t_cycle - last
                    last = t_cycle
                    self._hil_step(dt)
                if "HMI_HEARTBEAT" in self.tpl.by_tag and t_cycle - last_hb >= 1.0:
                    last_hb = t_cycle
                    self._hb = (self._hb + 1) % 65536
                    self.link.write("HMI_HEARTBEAT", self._hb)
                vals = self.link.read_all()
                if all(v is None for v in vals.values()):
                    raise ModbusError("no response")
                if fails:
                    self.on_status(tr("eng.restored"), True)
                fails = 0
                now = time.time() - self.t0
                self.values.update(vals)
                for tag, v in vals.items():
                    if v is not None:
                        self.history[tag].append((now, v))
                self.on_values(dict(self.values), now)
            except Exception as e:  # noqa: BLE001
                fails += 1
                if fails == 1 or fails % 10 == 0:
                    self.on_log(tr("eng.comm_error_log", err=e))
                    self.on_status(tr("eng.comm_error", n=fails), False)
                try:
                    if self.link and not self.link.connected:
                        self.link.connect()
                except Exception:  # noqa: BLE001
                    pass
            self._stop.wait(max(0.0, self.period - (time.monotonic() - t_cycle)))

    def _flush_writes(self):
        while True:
            try:
                _, tag, value, force = self._writes.get_nowait()
            except queue.Empty:
                return
            try:
                self.link.write(tag, value, force)
                s = self.tpl.get(tag)
                self.on_log(tr("eng.written", tag=s.tag, val=s.fmt(value)))
            except Exception as e:  # noqa: BLE001
                self.on_log(tr("eng.write_error", tag=tag, err=e))

    def _hil_step(self, dt: float):
        """HIL: the Python process model computes the sensors from the PLC outputs
        and writes them to the PLC (owner=process signals)."""
        v = dict(self.values)
        upd = self.model.process_step(min(dt, 2.0), v)
        proc = [s for s in self.tpl.signals if s.owner == "process" and s.tag in upd]
        off = self.tpl.address_offset
        for b in self.tpl.blocks(proc):
            regs: list[int] = []
            for s in b.signals:
                regs += s.encode(upd[s.tag], self.tpl.word_order)
            self.link.write_raw(b.area, b.start + off, regs)
