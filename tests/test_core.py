"""Headless tests: virtual PLC + Modbus client + commands.  Run:  python -m pytest -q"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fryersim.commands import CommandProcessor  # noqa: E402
from fryersim.engine import Engine  # noqa: E402
from fryersim.fakeplc import FakePLC, store_read_values, store_write_values  # noqa: E402
from fryersim.signals import load_template  # noqa: E402

TPL = "fryer_mb502_m172"


def test_template_contiguous_from_8960():
    tpl = load_template(TPL)
    assert [s.address + tpl.address_offset for s in tpl.signals] == list(range(8960, 8960 + len(tpl.signals)))
    assert all(s.area == "hr" for s in tpl.signals)
    assert len(tpl.blocks()) == 1                       # one read request for everything
    s = tpl.get("OIL_T_L")
    assert s.encode(177.2) == [1772] and abs(s.decode([1772]) - 177.2) < 1e-9
    assert tpl.get("CMD_COOK_L").pulse and not tpl.get("CMD_ENABLE").pulse
    assert sum(s.alarm for s in tpl.signals) == 15     # ALARM_WORD bits 0..14


def test_model_runs_offline():
    tpl = load_template(TPL)
    plc = FakePLC(tpl, port=0)
    store_write_values(plc.store, tpl, {"CMD_ENABLE": 1})
    for _ in range(2000):                               # 13 simulated minutes
        plc.step(0.4)
    v = store_read_values(plc.store, tpl)
    assert v["VAT_STATE_L"] == 2 and v["VAT_STATE_R"] == 2, v
    assert abs(v["OIL_T_L"] - 177) < 2.5
    store_write_values(plc.store, tpl, {"CMD_COOK_L": 1})
    for _ in range(100):
        plc.step(0.4)
    v = store_read_values(plc.store, tpl)
    assert v["VAT_STATE_L"] == 3 and v["CMD_COOK_L"] == 0 and v["BSKT_POS_L"] > 99


def test_engine_and_commands():
    tpl = load_template(TPL)
    e = Engine(tpl)
    assert e.start("sim", period=0.2)
    try:
        e.fakeplc.speed = 30
        cp = CommandProcessor(e)
        assert "OK" in cp.execute("start")
        assert "OK" in cp.execute("SP_COOK_T_R = 175")
        assert "OK" in cp.execute("w SP_COOK_TIME_L 150")
        time.sleep(2)
        assert "175.0" in cp.execute("read SP_COOK_T_R")
        assert "150 s (2:30)" in cp.execute("read SP_COOK_TIME_L")
        assert e.values["UNIT_STATE"] in (1, 2)
        assert "ACTIVATED" in cp.execute("fault filters_out on")
        time.sleep(1.5)
        assert e.values["AL_INTERLOCK"] == 1 and e.values["UNIT_STATE"] == 9
        cp.execute("fault filters_out off")
        time.sleep(1.5)
        assert e.values["AL_INTERLOCK"] == 0
        assert "CMD_COOK_L" in cp.execute("cook L") and "CMD_COOK_R" in cp.execute("cook")
        assert "Usage" in cp.execute("cook X")
        assert "HR 8960" in cp.execute("raw read hr 8960 2")
        assert "ERROR" in cp.execute("w OIL_T_L 10")       # read-only
        assert "ERROR" in cp.execute("w SP_COOK_T_L 250")  # out of range
    finally:
        e.stop()


def test_hil_mode_writes_process_values():
    """HIL against the virtual PLC server: the local model writes the measurements to the 'PLC'."""
    tpl = load_template(TPL)
    plc = FakePLC(tpl, port=0)
    plc.server.start()  # server only, without the virtual PLC model
    e = Engine(tpl)
    try:
        assert e.start("hil", "127.0.0.1", plc.port, period=0.2)
        e.sim_model.vat["L"].t = e.sim_model.vat["L"].t_meas = 150.0
        time.sleep(1.5)
        assert abs(e.values["OIL_T_L"] - 150.0) < 1, e.values["OIL_T_L"]
        assert e.values["OIL_LVL_R"] == 100.0
    finally:
        e.stop()
        plc.server.stop()


def test_languages():
    from fryersim.i18n import TEXT, set_language
    tpl = load_template(TPL)
    s = tpl.get("VAT_STATE_L")
    try:
        for lang, label in (("en", "Cooking"), ("fr", "Cuisson"), ("es", "Cocinando")):
            set_language(lang)
            assert s.enum[3] == label
        set_language("es")
        assert tpl.get("OIL_T_L").name == "Temp. aceite tina izquierda"
        assert "Comandos" in CommandProcessor(Engine(tpl)).execute("help")
    finally:
        set_language("en")
    for key, entry in TEXT.items():
        assert set(entry) == {"en", "fr", "es"}, key
    for sig in tpl.signals:
        assert set(sig._name) == {"en", "fr", "es"}, sig.tag


def test_plc_address_shift_on_the_wire():
    """The M172 template sends table address N as protocol address N-1; the virtual PLC uses no shift."""
    from fryersim.fakeplc import FakePLC
    from fryersim.modbus_link import ModbusLink
    from fryersim.signals import load_template
    tpl = load_template("fryer_mb502_m172")
    assert tpl.plc_address_shift == -1
    plc = FakePLC(tpl, "127.0.0.1", 0)
    plc.start()
    try:
        link = ModbusLink(tpl, "127.0.0.1", plc.port)
        assert link.connect()
        link.shift = -1
        link.write_raw("hr", 9001, [1234])
        assert plc.store.read("hr", 9000, 1) == [1234]
        assert link.read_raw("hr", 9001, 1) == [1234]
        link.close()
    finally:
        plc.stop()


def _hil_loop(m, v, seconds, **cmd):
    """Process every 0.5 s with the outputs of the last PLC scan (like HIL), control every 0.1 s."""
    v.update(cmd)
    temps = []
    for i in range(int(seconds * 10)):
        if i % 5 == 0:
            v.update(m.process_step(0.5, dict(v)))
        v.update(m.control_step(0.1, dict(v)))
        temps.append(v["OIL_T_L"])
    return temps


def test_demo_speed_heats_fast_and_stays_stable():
    from fryersim.models import create_model
    tpl = load_template("fryer_mb502_m172")
    m = create_model("fryer", tpl)
    m.set_param("demo_x", 50)
    assert m.params["demo_x"] == 20                      # clamped to x20
    v = m.initial_values()
    _hil_loop(m, v, 60, CMD_ENABLE=1)
    assert v["VAT_STATE_L"] == 2 and abs(v["OIL_T_L"] - 177) < 1.5   # ready in 1 min instead of ~11
    temps = _hil_loop(m, v, 120, CMD_COOK_L=1)
    assert min(temps) > 150 and max(temps) < 182 and not v["ALARM_WORD"]
    temps = _hil_loop(m, v, 120)
    assert max(temps[-300:]) - min(temps[-300:]) < 1.0   # settled, no oscillation


def test_preheat_jumps_the_oil_temperature():
    from fryersim.commands import CommandProcessor
    from fryersim.engine import Engine
    tpl = load_template("fryer_mb502_m172")
    e = Engine(tpl)
    assert e.start("sim")
    try:
        c = CommandProcessor(e)
        assert "170" in c.execute("preheat L 170")
        assert abs(e.sim_model.vat["L"].t - 170) < 0.01 and e.sim_model.vat["R"].t < 40
        c.execute("preheat")                               # both vats to their cook setpoint
        assert abs(e.sim_model.vat["R"].t - 177) < 0.01
        assert "x10" in c.execute("demo 10") and e.sim_model.params["demo_x"] == 10
    finally:
        e.stop()
