"""Console command interpreter (GUI-independent). Command keywords are always English."""
from __future__ import annotations

import shlex
from typing import Callable

from .engine import Engine
from .i18n import tr


def help_text() -> str:
    return tr("cmd.help")


class CommandProcessor:
    def __init__(self, engine: Engine,
                 trend_add: Callable[[str], None] = lambda t: None,
                 trend_remove: Callable[[str], None] = lambda t: None,
                 trend_list: Callable[[], list[str]] = lambda: []):
        self.e = engine
        self.trend_add, self.trend_remove, self.trend_list = trend_add, trend_remove, trend_list

    def execute(self, line: str) -> str:
        line = line.strip()
        if not line:
            return ""
        try:
            if "=" in line and not line.lower().startswith(("raw", "sim")):
                tag, val = line.split("=", 1)
                return self._write(tag.strip(), val.strip())
            parts = shlex.split(line)
            cmd, args = parts[0].lower(), parts[1:]
            handler = getattr(self, f"cmd_{cmd}", None) or {
                "r": self.cmd_read, "w": self.cmd_write, "del": self.cmd_remove, "rm": self.cmd_remove,
                "?": self.cmd_help, "ls": self.cmd_list}.get(cmd)
            if handler is None:
                # a bare "SAT" = read
                if len(parts) == 1 and parts[0].upper() in self.e.tpl.by_tag:
                    return self.cmd_read([parts[0]])
                return tr("cmd.unknown", cmd=cmd)
            return handler(args)
        except KeyError as ex:
            return tr("cmd.error", err=ex.args[0] if ex.args else ex)
        except Exception as ex:  # noqa: BLE001
            return tr("cmd.error", err=ex)

    # ------------------------------------------------------------------
    def cmd_help(self, a):
        return help_text()

    def cmd_list(self, a):
        grp = " ".join(a).lower()
        rows = []
        for s in self.e.tpl.signals:
            if grp and grp not in s.group.lower() and grp not in s.group_id.lower():
                continue
            rows.append(f"{s.tag:<16}{s.fmt(self.e.values.get(s.tag)):<22}{s.access:<3} {s.name}")
        return "\n".join(rows) or tr("cmd.no_results")

    def cmd_read(self, a):
        if not a:
            return tr("cmd.usage_read")
        out = []
        for tag in a:
            s = self.e.tpl.get(tag)
            v = self.e.read_now(s.tag)
            out.append(f"{s.tag} = {s.fmt(v)}")
        return "\n".join(out)

    def _write(self, tag, val):
        s = self.e.tpl.get(tag)
        v = s.parse(val)
        self.e.write_now(s.tag, v)
        return f"{s.tag} <- {s.fmt(v)}  OK"

    def cmd_write(self, a):
        if len(a) < 2:
            return tr("cmd.usage_write")
        return self._write(a[0], " ".join(a[1:]))

    def cmd_info(self, a):
        s = self.e.tpl.get(a[0])
        off = self.e.tpl.address_offset
        lines = [f"{s.tag}: {s.name}",
                 tr("cmd.info_modbus", area=s.area.upper(), addr=s.address + off, type=s.type, scale=s.scale, unit=s.unit),
                 tr("cmd.info_access", access=s.access, owner=s.owner, group=s.group),
                 tr("cmd.info_range", min=s.min, max=s.max, default=s.default)]
        if s.enum:
            lines.append(tr("cmd.info_values", v=", ".join(f"{k}={v}" for k, v in s.enum.items())))
        lines.append(tr("cmd.info_current", v=s.fmt(self.e.values.get(s.tag))))
        return "\n".join(lines)

    def cmd_add(self, a):
        for tag in a:
            self.trend_add(self.e.tpl.get(tag).tag)
        return tr("cmd.added", tags=", ".join(t.upper() for t in a))

    def cmd_remove(self, a):
        for tag in a:
            self.trend_remove(self.e.tpl.get(tag).tag)
        return tr("cmd.removed", tags=", ".join(t.upper() for t in a))

    def cmd_trend(self, a):
        return tr("cmd.in_chart", tags=", ".join(self.trend_list()) or tr("cmd.empty"))

    def cmd_start(self, a):
        return self._write("CMD_ENABLE", "1")

    def cmd_stop(self, a):
        return self._write("CMD_ENABLE", "0")

    def cmd_reset(self, a):
        return self._write("CMD_ALARM_RESET", "1")

    def _vat_pulse(self, base, a):
        """cook / cancel / filter <L|R> -> pulse CMD_<base>_L or _R (both vats if no side given)."""
        sides = [x.upper() for x in a] or ["L", "R"]
        out = []
        for side in sides:
            if side not in ("L", "R"):
                return tr("cmd.usage_vat", cmd=base.lower())
            out.append(self._write(f"CMD_{base}_{side}", "1"))
        return "\n".join(out)

    def cmd_cook(self, a):
        return self._vat_pulse("COOK", a)

    def cmd_cancel(self, a):
        return self._vat_pulse("CANCEL", a)

    def cmd_filter(self, a):
        return self._vat_pulse("FILTER", a)

    def cmd_idle(self, a):
        return self._write("CMD_IDLE", "1")

    def cmd_alarms(self, a):
        act = [s for s in self.e.tpl.signals if s.alarm and self.e.values.get(s.tag)]
        return "\n".join(f"! {s.tag}: {s.name}" for s in act) or tr("cmd.no_alarms")

    def cmd_raw(self, a):
        if len(a) < 3:
            return tr("cmd.usage_raw")
        op, area, addr = a[0].lower(), a[1].lower(), int(a[2])
        if not self.e.link:
            return tr("eng.not_connected")
        if op == "read":
            n = int(a[3]) if len(a) > 3 else 1
            vals = self.e.link.read_raw(area, addr, n)
            return "\n".join(f"{area.upper()} {addr + i}: {v}" for i, v in enumerate(vals))
        if op == "write":
            vals = [int(x, 0) for x in a[3:]]
            self.e.link.write_raw(area, addr, vals)
            return f"{area.upper()} {addr} <- {vals} OK"
        return tr("cmd.bad_raw")

    def cmd_shift(self, a):
        """shift [n]: address shift on the wire to a real PLC (protocol address = table address + n)."""
        if a:
            self.e.tpl.plc_address_shift = int(a[0])
            if self.e.link and self.e.mode != "sim":
                self.e.link.shift = self.e.tpl.plc_address_shift
        n = self.e.tpl.plc_address_shift
        return tr("cmd.shift", n=n, ex=8960 + n)

    def _model(self):
        m = self.e.sim_model
        if m is None:
            raise RuntimeError(tr("cmd.sim_only"))
        return m

    def cmd_fault(self, a):
        m = self._model()
        if not a:
            return "\n".join(f"{k:<12}{tr('cmd.active') if m.faults[k] else 'off':<8}{m.fault_text(k)}" for k in m.FAULTS)
        name = a[0].lower()
        on = (a[1].lower() in ("on", "1", "yes", "si", "oui")) if len(a) > 1 else not m.faults.get(name, False)
        m.set_fault(name, on)
        return tr("cmd.fault_on" if on else "cmd.fault_off", name=name)

    def cmd_sim(self, a):
        m = self._model()
        if not a:
            return "\n".join(f"{k:<12}{m.params.get(k, ''):<10}{m.param_text(k)}" for k in m.PARAMS)
        if a[0].lower() == "oil_t":                      # sim oil_t L 170
            return self.cmd_preheat(a[1:])
        if len(a) < 2:
            return tr("cmd.usage_sim")
        val = float("nan") if a[1].lower() == "auto" else float(a[1])
        m.set_param(a[0].lower(), val)
        return f"{a[0]} = {a[1]}"

    def cmd_demo(self, a):
        """demo [x]: demo speed of the thermal process (x1..x20), PLC timers stay real time."""
        m = self._model()
        if a:
            m.set_param("demo_x", float(a[0].lower().lstrip("x")))
        return tr("cmd.demo", v=f"{m.params['demo_x']:g}")

    def cmd_preheat(self, a):
        """preheat [L|R] [temp]: the oil jumps to temp (default: the cook setpoint of the vat)."""
        m = self._model()
        sides, temp = ["L", "R"], None
        for x in a:
            if x.upper() in ("L", "R"):
                sides = [x.upper()]
            elif x.lower() not in ("both", "all"):
                temp = float(x)
        out = []
        for side in sides:
            t = temp
            if t is None:
                t = self.e.values.get(f"SP_COOK_T_{side}") or self.e.tpl.get(f"SP_COOK_T_{side}").default or 177.0
            m.set_oil_temp(side, t)
            out.append(tr("cmd.preheat", side=side, t=f"{m.vat[side].t:.0f}"))
        return "\n".join(out)

    def cmd_speed(self, a):
        if not self.e.fakeplc:
            return tr("cmd.simulation_only")
        if a:
            self.e.fakeplc.speed = max(0.1, min(60.0, float(a[0])))
        return tr("cmd.speed", v=f"{self.e.fakeplc.speed:g}")
