"""Runs the M172 Structured Text program (plc/st) in closed loop with the fryer process model (HIL).

P000_Main is executed every 100 ms exactly as the PLC task would; it calls the other programs.
The Python process model reads the PLC outputs and writes the measurements back, like the
simulator does in "Real PLC + simulated process (HIL)" mode.
"""
import csv
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from st_subset import DEF, FUNCS, POU, compile_pou, parse_vars, strip_comments  # noqa: E402
from fryersim.models.fryer import FryerModel  # noqa: E402
from fryersim.signals import load_template  # noqa: E402

ST_DIR = os.path.join(os.path.dirname(__file__), "..", "plc", "st")
CSV_PATH = os.path.join(ST_DIR, "..", "status_variables_m172.csv")
DT = 0.1


def _globals(fname):
    src = strip_comments(open(os.path.join(ST_DIR, fname), encoding="utf-8").read())
    consts = set()
    for blk in re.findall(r"VAR_GLOBAL CONSTANT\s(.*?)END_VAR", src, re.S):
        consts |= set(parse_vars("VAR_GLOBAL " + blk + " END_VAR"))
    return parse_vars(src), consts


def _init(t, init):
    if init is None:
        return DEF[t]
    v = eval(init.replace("TRUE", "True").replace("FALSE", "False"), dict(FUNCS))  # noqa: S307
    return float(v) if t == "REAL" else v


def _fb_class(path, glob_vals, glob_types, fbtypes, consts):
    """Python class for a FUNCTION_BLOCK file: call(**inputs), outputs as attributes."""
    _, name, vs, toks = compile_pou(path, glob_types)

    class FB:
        def __init__(self):
            self.p = POU(name, vs, toks, glob_vals, glob_types, fbtypes, consts=consts)

        def call(self, **kw):
            for k, v in kw.items():
                self.p.L[k] = self.p.coerce(k, v)
            self.p.run(self.p.L, glob_vals)

        def __getattr__(self, item):
            return self.p.L[item]

    FB.__name__ = name
    return FB


class Plc:
    """The whole plc/st project: globals + function blocks + every Pnnn program."""

    def __init__(self):
        mb, _ = _globals("GVL_Modbus.st")
        fr, consts = _globals("GVL_Fryer.st")
        assert not set(mb) & set(fr)
        self.mb_types = {k: t for k, (t, _) in mb.items()}
        gvars = {**mb, **fr}
        self.types = {k: t for k, (t, _) in gvars.items()}
        self.G = {k: _init(t, i) for k, (t, i) in gvars.items()}

        fb_pi = _fb_class(os.path.join(ST_DIR, "FB_PI.st"), {}, {}, {}, ())
        fb_vat = _fb_class(os.path.join(ST_DIR, "FB_Vat.st"), self.G, self.types, {"FB_PI": fb_pi}, consts)
        fbtypes = {"FB_PI": fb_pi, "FB_Vat": fb_vat}

        self.progs = {}
        pous = []
        for path in sorted(glob.glob(os.path.join(ST_DIR, "[0-9][0-9][0-9]_*.st"))):
            kind, name, vs, toks = compile_pou(path, self.types)
            # file "330_Vat_Left.st" holds PROGRAM "P330_Vat_Left"
            assert kind == "PROGRAM" and name == "P" + os.path.basename(path)[:-3], (path, name)
            pous.append((name, vs, toks))
        stubs = {n: (lambda: None) for n, _, _ in pous}
        for name, vs, toks in pous:
            self.progs[name] = POU(name, vs, toks, self.G, self.types, fbtypes, progs=stubs, consts=consts)
        for n, p in self.progs.items():
            stubs[n] = (lambda p=p: p.run(p.L, self.G))

    def scan(self):
        self.progs["P000_Main"].run(self.progs["P000_Main"].L, self.G)


def test_every_program_is_called():
    plc = Plc()
    calls = set()
    for p in plc.progs.values():
        calls |= set(re.findall(r"PROGS\['(\w+)'\]", p.code))
    assert calls == set(plc.progs) - {"P000_Main"}


def test_status_variables_match_template_and_csv():
    plc = Plc()
    tpl = load_template("fryer_mb502_m172")
    gtypes = plc.mb_types
    for s in tpl.signals:
        exp = {"INT16": "INT", "UINT16": "UINT", "BOOL": "BOOL"}[s.type]
        assert gtypes[s.tag] == exp or (s.tag == "ALARM_WORD" and gtypes[s.tag] == "WORD"), s.tag
    assert list(gtypes) == [s.tag for s in tpl.signals]          # same order = same contiguous addresses
    assert [s.address for s in tpl.signals] == list(range(len(tpl.signals)))   # no gaps
    raw = open(CSV_PATH, "rb").read()
    assert raw.count(b"\r\n") == len(tpl.signals) + 1 and raw.isascii()        # Machine Expert import file
    with open(CSV_PATH, encoding="ascii", newline="") as f:
        rows = list(csv.DictReader(f))
    assert [(r["Name"], int(r["Address"]), r["IEC type"]) for r in rows] == \
        [(s.tag, s.address + tpl.address_offset, gtypes[s.tag]) for s in tpl.signals]
    for r in rows:
        s = tpl.by_tag[r["Name"]]
        assert r["ReadOnly"] == ("True" if s.owner == "plc" else "False"), s.tag


class Rig:
    """PLC program + process model exchanging the Modbus registers every 100 ms."""

    def __init__(self):
        self.plc = Plc()
        self.G, self.types = self.plc.G, self.plc.mb_types
        self.tpl = load_template("fryer_mb502_m172")
        self.model = FryerModel(self.tpl)
        self.t, self.hb = 0.0, 0
        for k, v in self.model.initial_values().items():
            if self.tpl.by_tag[k].owner == "process":
                self.G[k] = self.reg(k, v)

    def reg(self, tag, val):
        if self.types[tag] == "BOOL":
            return bool(val)
        r = self.tpl.by_tag[tag].encode(val)[0]
        return r - 65536 if self.types[tag] == "INT" and r > 32767 else r

    def eng(self, tag):
        return self.tpl.by_tag[tag].decode([int(self.G[tag]) & 0xFFFF])

    def run(self, seconds, **hmi):
        for k, v in hmi.items():
            self.G[k] = self.reg(k, v)
        for _ in range(int(round(seconds / DT))):
            self.t += DT
            if int(self.t) != int(self.t - DT):
                self.hb = (self.hb + 1) % 65536
                self.G["HMI_HEARTBEAT"] = self.hb
            self.plc.scan()
            v = {s.tag: self.eng(s.tag) for s in self.tpl.signals}
            for k, val in self.model.process_step(DT, v).items():
                self.G[k] = self.reg(k, val)

    def __getitem__(self, tag):
        return self.eng(tag)

    def show(self, label):
        g = self.__getitem__
        print(f"{label:28s} unit={g('UNIT_STATE'):.0f} L: st={g('VAT_STATE_L'):.0f} T={g('OIL_T_L'):6.1f} "
              f"heat={g('HEAT_OUT_L'):5.1f} lvl={g('OIL_LVL_L'):5.1f} pos={g('BSKT_POS_L'):5.1f} "
              f"rem={g('COOK_REMAIN_L'):.0f} b={g('BATCH_CNT_L'):.0f} | R: st={g('VAT_STATE_R'):.0f} "
              f"T={g('OIL_T_R'):6.1f} | pan={g('PAN_LVL'):5.1f} pump={g('PUMP_RUN'):.0f} "
              f"air={g('HOOD_AIRFLOW'):.0f} alarms=0x{int(g('ALARM_WORD')):04X} hb={g('PLC_HEARTBEAT'):.0f}")


def test_plc_program_closed_loop():
    r = Rig()
    G = r.G
    r.run(0.1)
    r.show("after init (defaults)")
    assert (G["SP_COOK_T_L"], G["SP_COOK_TIME_L"], G["SP_COOK_TIME_R"], G["SP_IDLE_T"], G["SP_FILTER_BATCHES"]) \
        == (1770, 180, 210, 1210, 8)

    # ---- cold start: hood first, then heating to 177 degC
    r.run(20, CMD_ENABLE=1)
    r.show("fryer ON 20 s")
    assert r["HOOD_FAN"] and r["HOOD_AIRFLOW"] > 800 and r["VAT_STATE_L"] == 1 and r["HEAT_OUT_L"] > 99
    r.run(780)
    r.show("heated 13 min")
    assert r["VAT_STATE_L"] == 2 and r["VAT_STATE_R"] == 2 and abs(r["OIL_T_L"] - 177) < 2.5
    assert r["UNIT_STATE"] == 2                          # fryer state: Ready
    assert abs(r["PLC_HEARTBEAT"] - r.t) < 3

    # ---- cook cycle on the left vat: basket down, countdown, temperature drop and recovery
    r.run(0.5, CMD_COOK_L=1)
    assert not G["CMD_COOK_L"]                          # the PLC cleared the pulse
    r.run(30)
    r.show("cooking 30 s")
    assert r["VAT_STATE_L"] == 3 and r["LIFT_DOWN_L"] and r["BSKT_POS_L"] > 99
    assert r["UNIT_STATE"] == 3                          # fryer state: Cooking
    assert 150 < r["COOK_REMAIN_L"] < 175 and r["OIL_T_L"] < 172 and r["HEAT_OUT_L"] > 50
    r.run(160)
    r.show("cook finished")
    assert r["VAT_STATE_L"] in (4, 2) and r["BATCH_CNT_L"] == 1 and not r["LIFT_DOWN_L"]
    r.run(60)
    assert r["VAT_STATE_L"] == 2 and abs(r["OIL_T_L"] - 177) < 3

    # ---- filtering on the right vat: drain, circulate, refill, reheat
    r.run(0.5, CMD_FILTER_R=1)
    r.run(5)
    r.show("filter R: draining")
    assert r["VAT_STATE_R"] == 6 and r["HEAT_OUT_R"] == 0 and r["DRAIN_OPEN_R"] and r["UNIT_STATE"] == 4
    r.run(0.5, CMD_FILTER_L=1)                         # pump busy: the left vat stays ready
    assert r["VAT_STATE_L"] == 2
    r.run(60)
    r.show("filter R: filtering")
    assert r["VAT_STATE_R"] == 7 and r["PUMP_RUN"] and r["RET_VALVE_R"] and r["PAN_LVL"] > 50
    r.run(200)
    r.show("filter R: done")
    assert r["VAT_STATE_R"] in (1, 2) and r["OIL_LVL_R"] >= 97 and not r["PUMP_RUN"] and r["BATCH_CNT_R"] == 0

    # ---- forced filtering: batches reached -> cook refused
    r.run(0.5, SP_FILTER_BATCHES=1)
    r.run(1, CMD_COOK_L=1)
    assert r["VAT_STATE_L"] == 2 and not r["LIFT_DOWN_L"]
    r.run(0.5, SP_FILTER_BATCHES=8)

    # ---- welded contactor on the left: hi-limit trips (E-04), vat in Fault
    r.model.set_fault("contactor_l", True)
    r.run(600)
    r.show("contactor L welded")
    assert r["HL_TRIP_L"] and r["AL_HI_LIMIT_L"] and r["VAT_STATE_L"] == 9 and r["UNIT_STATE"] == 9
    assert int(r["ALARM_WORD"]) & 0x0001
    r.model.set_fault("contactor_l", False)
    r.run(900)                                          # cool down below 200 degC
    r.run(0.5, CMD_ALARM_RESET=1)
    assert r["AL_HI_LIMIT_L"]                           # thermostat not reset yet: alarm stays
    r.model.set_param("hl_reset", 1)                    # push the reset button on the thermostat...
    r.run(1)
    assert not r["HL_TRIP_L"]
    r.run(0.5, CMD_ALARM_RESET=1)                       # ...then reset the alarms on the HMI
    r.run(5)
    r.show("hi-limit reset")
    assert not r["AL_HI_LIMIT_L"] and r["VAT_STATE_L"] in (1, 2) and r["UNIT_STATE"] in (1, 2)

    # ---- jammed lift on the right (E-01BR)
    r.model.set_fault("lift_r", True)
    r.run(0.5, CMD_COOK_R=1)
    r.run(15)
    r.show("lift R jammed")
    assert r["AL_LIFT_R"] and r["VAT_STATE_R"] == 9 and int(r["ALARM_WORD"]) & 0x0200
    r.model.set_fault("lift_r", False)
    r.run(0.5, CMD_ALARM_RESET=1)
    r.run(5)
    assert not r["AL_LIFT_R"] and r["VAT_STATE_R"] in (1, 2)

    # ---- clogged HEPA filter: warning, then airflow too low -> fryer shut off
    r.model.set_fault("hood_filter", True)
    r.run(80)
    r.show("HEPA loading")
    assert r["AL_HOOD_FILTER"]
    r.run(120)
    r.show("hood airflow low")
    assert r["AL_HOOD_AIRFLOW"] and r["VAT_STATE_L"] == 0 and r["HEAT_OUT_L"] == 0 and r["UNIT_STATE"] == 9
    r.model.set_fault("hood_filter", False)
    r.run(20)
    r.run(0.5, CMD_ALARM_RESET=1)
    r.run(10)
    assert not r["AL_HOOD_AIRFLOW"] and r["VAT_STATE_L"] in (1, 2)

    # ---- fire suppression discharged: everything off, blower off
    r.model.set_fault("fire", True)
    r.run(2)
    assert r["AL_FIRE"] and not r["HOOD_FAN"] and r["VAT_STATE_R"] == 0
    r.model.set_fault("fire", False)                    # system recharged by the technician
    r.run(1)
    r.run(0.5, CMD_ALARM_RESET=1)
    r.run(5)
    assert not r["AL_FIRE"] and r["HOOD_FAN"]

    # ---- fryer OFF, then communication lost
    r.run(5, CMD_ENABLE=0)
    assert r["UNIT_STATE"] == 0 and r["VAT_STATE_L"] == 0 and not r["HOOD_FAN"]
    r.run(30, CMD_ENABLE=1)
    for _ in range(150):                                # 15 s without HMI heartbeat
        r.plc.scan()
    r.show("communication lost")
    assert int(r["ALARM_WORD"]) & 0x8000 and r["VAT_STATE_L"] == 0 and r["HEAT_OUT_L"] == 0
