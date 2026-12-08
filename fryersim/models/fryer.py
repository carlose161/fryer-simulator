"""Automatic fryer model: two vats with auto-lift baskets, shared filtration pump and
ventless hood (based on the Resfab MB-502ATV). Process physics + reference control.

Oil path:
    Vat L / Vat R --[drain valve]--> Filter pan --> Pump --[return valve L/R]--> Vat L / Vat R

The reference control (control_step) is the same logic as the M172 Structured Text program
in plc/st (FB_Vat + P3xx programs): same states, thresholds and PI controller.
"""
from __future__ import annotations

import math

from .base import MachineModel

# ----------------------------------------------------------------------------- physics
HEATER_KW = 14.4          # per vat (spec sheet: 2 x 14.4 kW)
OIL_KG = 25.0             # 55 lb of shortening per vat at the fill line
OIL_CP = 2.0              # kJ/kg.K
STEEL_C = 8.0             # kJ/K, vat + elements
LOSS_UA = 0.012           # kW/K to the kitchen
HI_LIMIT_T = 232.0        # degC (450 degF) mechanical hi-limit thermostat
DRAIN_RATE = 2.5          # % of a vat per second through the drain valve
PUMP_RATE = 1.8           # % of a vat per second (8 gal/min pump)
LIFT_RATE = 25.0          # % per second (4 s full travel)
HOOD_NOMINAL = 850.0      # m3/h (500 CFM)

# ----------------------------------------------------------------------------- control (= GVL_Fryer.st)
T_CYCLE = 0.1
HEAT_KP, HEAT_TI = 8.0, 120.0
READY_BAND, REHEAT_BAND = 2.0, 15.0
DONE_TIME = 5.0
LIFT_DOWN_POS, LIFT_UP_POS, LIFT_TIMEOUT = 90.0, 10.0, 10.0
LOW_OIL_ON, LOW_OIL_OFF, LOW_OIL_DELAY = 80.0, 85.0, 3.0
PROBE_MIN, PROBE_MAX = -20.0, 260.0
NOHEAT_OUT, NOHEAT_TIME, NOHEAT_RISE = 90.0, 180.0, 5.0
DRAINED_LVL, REFILL_LVL, REFILL_TIMEOUT = 5.0, 97.0, 120.0
PUMP_OVL_A, PUMP_OVL_DELAY = 6.0, 15.0
HOOD_MIN_FLOW, HOOD_START_DELAY, HOOD_FAIL_DELAY = 500.0, 15.0, 10.0
HOOD_DP_ON, HOOD_DP_OFF, HOOD_DP_DELAY = 450.0, 400.0, 5.0

# vat states (VAT_STATE_x)
OFF, HEATING, READY, COOKING, DONE, IDLE, DRAINING, FILTERING, REFILLING, FAULT = range(10)
FILTER_STATES = (DRAINING, FILTERING, REFILLING)

ALARM_BITS = ["AL_HI_LIMIT_L", "AL_HI_LIMIT_R", "AL_LOW_OIL_L", "AL_LOW_OIL_R", "AL_PROBE_L", "AL_PROBE_R",
              "AL_NO_HEAT_L", "AL_NO_HEAT_R", "AL_LIFT_L", "AL_LIFT_R", "AL_PUMP_OVL", "AL_HOOD_FILTER",
              "AL_HOOD_AIRFLOW", "AL_INTERLOCK", "AL_FIRE"]          # bit 0..14 (bit 15: comm lost, PLC only)
PULSES = ("CMD_COOK_L", "CMD_COOK_R", "CMD_CANCEL_L", "CMD_CANCEL_R", "CMD_FILTER_L", "CMD_FILTER_R",
          "CMD_IDLE", "CMD_ALARM_RESET")


def lag(current: float, target: float, tau: float, dt: float) -> float:
    if tau <= 0:
        return target
    return current + (target - current) * (1 - math.exp(-dt / tau))


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


class PI:
    """Same formula as FB_PI.st."""

    def __init__(self, kp, ti, lo=0.0, hi=100.0):
        self.kp, self.ti, self.lo, self.hi = kp, ti, lo, hi
        self.i = 0.0

    def __call__(self, error, dt, reset=False, reset_val=0.0):
        if reset:
            self.i = reset_val
        p = self.kp * error
        # anti-windup: P + I stays inside [lo, hi] and the integral alone too, so a long saturation
        # (cold start) never drives the integral far negative and the approach stays fast and clean
        self.i = clamp(clamp(self.i + self.kp * error * dt / self.ti, self.lo - p, self.hi - p), self.lo, self.hi)
        return clamp(p + self.i, self.lo, self.hi)


# ============================================================================= process
# fryer state (UNIT_STATE) = P350_Common
U_OFF, U_HEATING, U_READY, U_COOKING, U_FILTERING, U_IDLE, U_FAULT = 0, 1, 2, 3, 4, 5, 9


def unit_state(fault, enable, sl, sr):
    """The most "active" state of the two vats, same order as P350_Common."""
    if fault:
        return U_FAULT
    if not enable:
        return U_OFF
    if {sl, sr} & {COOKING, DONE}:
        return U_COOKING
    if {sl, sr} & set(FILTER_STATES):
        return U_FILTERING
    if min(sl, sr) <= HEATING:
        return U_HEATING
    if READY in (sl, sr):
        return U_READY
    return U_IDLE


class VatProcess:
    def __init__(self):
        self.t = 25.0          # true oil temperature
        self.t_meas = 25.0     # thermocouple reading
        self.lvl = 100.0
        self.pos = 0.0
        self.heat = 0.0        # element power fraction (with thermal lag)
        self.hl = False        # hi-limit thermostat tripped
        self.t_dry = 0.0
        self.food = 0.0        # energy still to be absorbed by the product [kJ]
        self.in_oil = False
        self.drain = False
        self.drain_t = 0.0


class VatControl:
    """Mirror of FB_Vat.st (one instance per vat)."""

    def __init__(self):
        self.state = OFF
        self.t_state = 0.0
        self.remain = 0.0
        self.batches = 0
        self.pend = False
        self.cooked = False
        self.t_idle = 0.0
        self.t_low = 0.0
        self.t_noheat = 0.0
        self.t_start = 0.0
        self.t_lift = 0.0
        self.al_hl = self.al_low = self.al_probe = self.al_noheat = self.al_lift = False
        self.pi = PI(HEAT_KP, HEAT_TI, 0.0, 100.0)
        self.pi_reset = True
        self.heat = 0.0

    def step(self, dt, temp, lvl, pos, drain_open, hl_trip, enable, heat_ok, cook, cancel, filt, idle, reset,
             sp_cook, sp_time, sp_idle, idle_delay, filter_batches, filter_time, pump_free):
        st = self.state
        # ---------------- alarms
        if hl_trip:
            self.al_hl = True
        if temp < PROBE_MIN or temp > PROBE_MAX:
            self.al_probe = True
        if st not in FILTER_STATES and lvl < LOW_OIL_ON:
            self.t_low += dt
        else:
            self.t_low = 0.0
        if self.t_low >= LOW_OIL_DELAY:
            self.al_low = True
        elif lvl > LOW_OIL_OFF:
            self.al_low = False
        if st in (HEATING, IDLE) and self.heat >= NOHEAT_OUT:
            if self.t_noheat == 0.0:
                self.t_start = temp
            self.t_noheat += dt
            if self.t_noheat >= NOHEAT_TIME:
                if temp - self.t_start < NOHEAT_RISE:
                    self.al_noheat = True
                self.t_noheat = 0.0
        else:
            self.t_noheat = 0.0
        down = st == COOKING
        if (down and pos < LIFT_DOWN_POS) or (not down and pos > LIFT_UP_POS):
            self.t_lift += dt
        else:
            self.t_lift = 0.0
        if self.t_lift >= LIFT_TIMEOUT:
            self.al_lift = True
        if reset:
            if not hl_trip:
                self.al_hl = False
            self.al_probe = self.al_noheat = self.al_lift = False
            self.t_noheat = self.t_lift = 0.0
            if self.state == FAULT:
                self.state = OFF
        fault = self.al_hl or self.al_probe or self.al_noheat or self.al_lift
        filter_due = self.batches >= filter_batches

        # ---------------- state machine
        self.t_state += dt
        prev = self.state
        s = self.state
        if fault:
            s = FAULT
        elif not enable:
            if s != FAULT:
                s = OFF
        elif s == OFF:
            s = HEATING
        elif s == HEATING:
            if cook and not filter_due:
                self.pend = True
            if filt and pump_free:
                s = DRAINING
            elif temp >= sp_cook - READY_BAND:
                s = COOKING if (self.pend and not self.al_low) else READY
        elif s == READY:
            self.t_idle += dt
            if filt and pump_free:
                s = DRAINING
            elif cook and not filter_due and not self.al_low:
                s = COOKING
            elif idle or (self.cooked and self.t_idle >= idle_delay * 60.0):
                s = IDLE
            elif temp < sp_cook - REHEAT_BAND:
                s = HEATING
        elif s == COOKING:
            if pos >= LIFT_DOWN_POS:
                self.remain = max(0.0, self.remain - dt)
            if cancel:
                s = READY
            elif self.remain <= 0.0:
                s = DONE
        elif s == DONE:
            if self.t_state >= DONE_TIME:
                s = READY
        elif s == IDLE:
            if filt and pump_free:
                s = DRAINING
            elif cook and not filter_due:
                self.pend = True
                s = HEATING
            elif idle:
                s = HEATING
        elif s == DRAINING:
            if cancel:
                s = REFILLING
            elif drain_open and lvl < DRAINED_LVL:
                s = FILTERING
        elif s == FILTERING:
            if cancel or self.t_state >= filter_time:
                s = REFILLING
        elif s == REFILLING:
            if not drain_open and (lvl >= REFILL_LVL or self.t_state >= REFILL_TIMEOUT):
                self.batches = 0
                s = HEATING
        if s != prev:
            self.t_state = 0.0
            if s == COOKING:
                self.remain = float(sp_time)
                self.pend = False
                self.t_idle = 0.0
            elif s == DONE:
                if self.batches < 32767:
                    self.batches += 1
                self.cooked = True
            elif s == READY:
                self.t_idle = 0.0
            elif s in (OFF, DRAINING, FAULT):
                self.pend = False
        self.state = s

        # ---------------- heater
        sp = sp_idle if s == IDLE else sp_cook
        allowed = s in (HEATING, READY, COOKING, DONE, IDLE) and heat_ok and not self.al_low and not self.al_hl
        if allowed:
            self.heat = self.pi(sp - temp, dt, self.pi_reset, 0.0)
            self.pi_reset = False
        else:
            self.heat = 0.0
            self.pi_reset = True

        if s == COOKING:
            remain_out = self.remain
        elif s in (HEATING, READY, IDLE):
            remain_out = float(sp_time)
        else:
            remain_out = 0.0
        return {
            "state": s, "heat": self.heat, "lift": s == COOKING, "ret": s in (FILTERING, REFILLING),
            "pump": s in (FILTERING, REFILLING), "remain": remain_out, "batches": self.batches,
            "buzzer": s in (DONE, FAULT), "al_hl": self.al_hl, "al_low": self.al_low, "al_probe": self.al_probe,
            "al_noheat": self.al_noheat, "al_lift": self.al_lift,
        }


class FryerModel(MachineModel):
    FAULTS = ("lift_l", "lift_r", "heater_l", "heater_r", "contactor_l", "contactor_r", "probe_l", "probe_r",
              "leak_l", "leak_r", "pump_clog", "hood_filter", "filters_out", "fire")
    PARAMS = ("ambient", "load_kg", "product_t", "operator", "drain_l", "drain_r", "hl_reset", "demo_x")
    DEMO_MAX = 20.0

    def __init__(self, template):
        super().__init__(template)
        self.params = {"ambient": 25.0, "load_kg": 1.5, "product_t": -18.0, "operator": 1.0,
                       "drain_l": 0.0, "drain_r": 0.0, "hl_reset": 0.0, "demo_x": 1.0}
        self.t = 0.0
        self.vat = {"L": VatProcess(), "R": VatProcess()}
        self.pan = 0.0          # oil in the filter pan, % of one vat
        self.pan_t = 25.0
        self.airflow = 0.0
        self.hood_clog = 0.0
        self.pump_clog = 0.0
        # reference control
        self.ctl = {"L": VatControl(), "R": VatControl()}
        self.hb, self.hb_t = 0, 0.0
        self.t_hood_run = self.t_hood_fail = self.t_hood_dp = self.t_pump = 0.0
        self.al_hood_filter = self.al_hood_air = self.al_fire = self.al_pump = False

    def initial_values(self):
        v = super().initial_values()
        v.update(OIL_T_L=25.0, OIL_T_R=25.0, OIL_LVL_L=100.0, OIL_LVL_R=100.0, HOOD_FILTERS_IN=1)
        return v

    # ------------------------------------------------------------------ demo helpers
    def set_param(self, name, value):
        if name == "demo_x":
            value = clamp(float(value), 1.0, self.DEMO_MAX)
        super().set_param(name, value)

    def set_oil_temp(self, side: str, temp: float):
        """Demo: the oil of one vat jumps to a temperature (heater and probe follow)."""
        vp = self.vat[side.upper()]
        vp.t = vp.t_meas = clamp(float(temp), 0.0, 230.0)

    # ------------------------------------------------------------------ process
    def process_step(self, dt, v):
        """Process physics. The demo factor (param demo_x) speeds up only the thermal behaviour
        (heating, losses, product load, element and probe lag); the PLC timers stay in real time.
        Sub-steps keep each thermal step under 0.5 s of process time so the loop stays stable."""
        k = self.params.get("demo_x", 1.0) or 1.0
        n = max(1, math.ceil(dt * k / 0.5))
        out: dict[str, float] = {}
        for _ in range(n):
            out = self._process_step(dt / n, v, k)
        return out

    def _process_step(self, dt, v, k):
        p = self.params
        amb = p["ambient"]
        self.t += dt
        tdt = dt * k                           # thermal time step
        g = lambda tag: v.get(tag) or 0  # noqa: E731
        out: dict[str, float] = {}

        # ---- drain valves (simulated operator follows the screen prompts)
        for side, vp in self.vat.items():
            if p["operator"] >= 0.5:
                want = int(g(f"VAT_STATE_{side}")) in (DRAINING, FILTERING)
                vp.drain_t = vp.drain_t + dt if want != vp.drain else 0.0
                if vp.drain_t >= 2.0:          # 2 s reaction time
                    vp.drain, vp.drain_t = want, 0.0
            else:
                vp.drain = p[f"drain_{side.lower()}"] >= 0.5

        # ---- pump and filter pan
        self.pump_clog = lag(self.pump_clog, 1.0 if self.faults["pump_clog"] else 0.0, 20, dt)
        pump = bool(g("PUMP_RUN"))
        valves = [s for s in ("L", "R") if g(f"RET_VALVE_{s}")]
        if not pump:
            current, flow = 0.0, 0.0
        elif not valves:
            current, flow = 7.5, 0.0           # dead-headed pump
        elif self.pan < 1.0:
            current, flow = 2.6, 0.0           # running dry
        else:
            current = 4.2 + 3.6 * self.pump_clog + 0.05 * math.sin(self.t * 3)
            flow = min(self.pan, PUMP_RATE * (1 - 0.5 * self.pump_clog) * dt)
        self.pan -= flow
        self.pan_t = lag(self.pan_t, amb, 900, tdt)

        for side, vp in self.vat.items():
            s = side.lower()
            # oil in / out
            if self.faults[f"leak_{s}"]:
                vp.lvl = max(0.0, vp.lvl - 0.25 * dt)
            if vp.drain:
                out_f = min(vp.lvl, DRAIN_RATE * dt)
                vp.lvl -= out_f
                if out_f > 0:
                    self.pan_t = (self.pan_t * self.pan + vp.t * out_f) / (self.pan + out_f)
                    self.pan += out_f
            if side in valves and flow > 0:
                share = flow / len(valves)
                vp.t = (vp.t * vp.lvl + self.pan_t * share) / max(vp.lvl + share, 1e-6)
                vp.lvl = min(100.0, vp.lvl + share)

            # basket lift
            target = 100.0 if g(f"LIFT_DOWN_{side}") else 0.0
            if not self.faults[f"lift_{s}"]:
                step = LIFT_RATE * dt
                vp.pos = clamp(target, vp.pos - step, vp.pos + step)
            in_oil = vp.pos >= 60.0
            if in_oil and not vp.in_oil:       # basket dropped: product starts absorbing heat
                vp.food = p["load_kg"] * (3.5 * (100.0 - p["product_t"]) + 790.0)
            if not in_oil:
                vp.food = 0.0
            vp.in_oil = in_oil
            q_food = vp.food / 40.0
            vp.food = max(0.0, vp.food - q_food * tdt)

            # heating elements
            cmd = clamp(g(f"HEAT_OUT_{side}"), 0, 100) / 100.0
            if self.faults[f"contactor_{s}"]:
                cmd = 1.0
            if self.faults[f"heater_{s}"] or vp.hl:
                cmd = 0.0
            vp.heat = lag(vp.heat, cmd, 5, tdt)
            cap = OIL_KG * vp.lvl / 100 * OIL_CP + STEEL_C
            q_loss = LOSS_UA * (vp.t - amb) * (0.3 + 0.7 * vp.lvl / 100)
            vp.t += (HEATER_KW * vp.heat - q_loss - q_food) / cap * tdt

            # hi-limit thermostat: oil too hot or elements out of the oil
            vp.t_dry = vp.t_dry + dt if (vp.lvl < 50 and vp.heat > 0.2) else max(0.0, vp.t_dry - dt)
            if vp.t > HI_LIMIT_T or vp.t_dry > 20:
                vp.hl = True
            # technician pushes the reset button (only once the oil is below 200 degC)
            if vp.hl and (g("CMD_ALARM_RESET") or p["hl_reset"] >= 0.5) and vp.t < 200:
                vp.hl, vp.t_dry = False, 0.0

            vp.t_meas = lag(vp.t_meas, vp.t, 2, tdt)
            out[f"OIL_T_{side}"] = 600.0 if self.faults[f"probe_{s}"] else vp.t_meas
            out[f"OIL_LVL_{side}"] = vp.lvl
            out[f"BSKT_POS_{side}"] = vp.pos
            out[f"DRAIN_OPEN_{side}"] = 1 if vp.drain else 0
            out[f"HL_TRIP_{side}"] = 1 if vp.hl else 0

        p["hl_reset"] = 0.0                   # momentary button

        # ---- ventless hood
        self.hood_clog = lag(self.hood_clog, 1.0 if self.faults["hood_filter"] else 0.0,
                             60 if self.faults["hood_filter"] else 5, dt)
        removed = self.faults["filters_out"]
        fan = bool(g("HOOD_FAN"))
        target = HOOD_NOMINAL * (1.15 if removed else 1 - 0.5 * self.hood_clog) if fan else 0.0
        self.airflow = lag(self.airflow, target, 3, dt)
        q = self.airflow / HOOD_NOMINAL
        # a loaded HEPA filter: pressure drop up, airflow down
        dp = 0.0 if removed else 220 * q * q + (520 * self.hood_clog if fan else 0.0)

        out.update(PAN_LVL=self.pan, PUMP_CURRENT=current, HOOD_AIRFLOW=self.airflow, HOOD_FILTER_DP=dp,
                   HOOD_FILTERS_IN=0 if removed else 1, FIRE_DISCHARGED=1 if self.faults["fire"] else 0)
        return out

    # ------------------------------------------------------------------ control (virtual PLC)
    def control_step(self, dt, v):
        g = lambda tag, d=0.0: (v.get(tag) if v.get(tag) is not None else d)  # noqa: E731
        out: dict[str, float] = {}
        reset = bool(g("CMD_ALARM_RESET"))

        self.hb_t += dt
        if self.hb_t >= 1.0 - 0.5 * T_CYCLE:
            self.hb_t = 0.0
            self.hb = (self.hb + 1) % 65536
        out["PLC_HEARTBEAT"] = self.hb

        # ---- hood, fire, pump (P320_Safety)
        enable_cmd = bool(g("CMD_ENABLE"))
        if g("FIRE_DISCHARGED"):
            self.al_fire = True
        hood_fan = enable_cmd and not self.al_fire
        self.t_hood_run = self.t_hood_run + dt if hood_fan else 0.0
        if hood_fan and self.t_hood_run >= HOOD_START_DELAY and g("HOOD_AIRFLOW") < HOOD_MIN_FLOW:
            self.t_hood_fail += dt
        else:
            self.t_hood_fail = 0.0
        if self.t_hood_fail >= HOOD_FAIL_DELAY:
            self.al_hood_air = True
        self.t_hood_dp = self.t_hood_dp + dt if g("HOOD_FILTER_DP") > HOOD_DP_ON else 0.0
        if self.t_hood_dp >= HOOD_DP_DELAY:
            self.al_hood_filter = True
        elif g("HOOD_FILTER_DP") < HOOD_DP_OFF:
            self.al_hood_filter = False
        interlock = not g("HOOD_FILTERS_IN")
        self.t_pump = self.t_pump + dt if (g("PUMP_RUN") and g("PUMP_CURRENT") > PUMP_OVL_A) else 0.0
        if self.t_pump >= PUMP_OVL_DELAY:
            self.al_pump = True
        if reset:
            if not g("FIRE_DISCHARGED"):
                self.al_fire = False
            self.al_hood_air = self.al_pump = False
            self.t_hood_fail = self.t_pump = 0.0
        trip = self.al_fire or self.al_hood_air or interlock
        enable = enable_cmd and not trip
        heat_ok = hood_fan and g("HOOD_AIRFLOW") >= HOOD_MIN_FLOW

        # ---- vats (P330_Vat_Left, P340_Vat_Right)
        res = {}
        for side, other in (("L", "R"), ("R", "L")):
            pump_free = self.ctl[other].state not in FILTER_STATES
            res[side] = self.ctl[side].step(
                dt, g(f"OIL_T_{side}"), g(f"OIL_LVL_{side}"), g(f"BSKT_POS_{side}"), bool(g(f"DRAIN_OPEN_{side}")),
                bool(g(f"HL_TRIP_{side}")), enable, heat_ok, bool(g(f"CMD_COOK_{side}")),
                bool(g(f"CMD_CANCEL_{side}")), bool(g(f"CMD_FILTER_{side}")), bool(g("CMD_IDLE")), reset,
                g(f"SP_COOK_T_{side}", 177.0), g(f"SP_COOK_TIME_{side}", 180), g("SP_IDLE_T", 121.0),
                g("SP_IDLE_DELAY", 10), g("SP_FILTER_BATCHES", 8), g("SP_FILTER_TIME", 120), pump_free)
            r = res[side]
            out[f"VAT_STATE_{side}"] = r["state"]
            out[f"HEAT_OUT_{side}"] = r["heat"]
            out[f"COOK_REMAIN_{side}"] = math.ceil(r["remain"] - 1e-6)
            out[f"BATCH_CNT_{side}"] = r["batches"]
            out[f"LIFT_DOWN_{side}"] = 1 if r["lift"] else 0
            out[f"RET_VALVE_{side}"] = 1 if r["ret"] else 0
            out[f"AL_HI_LIMIT_{side}"] = r["al_hl"]
            out[f"AL_LOW_OIL_{side}"] = r["al_low"]
            out[f"AL_PROBE_{side}"] = r["al_probe"]
            out[f"AL_NO_HEAT_{side}"] = r["al_noheat"]
            out[f"AL_LIFT_{side}"] = r["al_lift"]

        # ---- common outputs (P350_Common)
        out["PUMP_RUN"] = 1 if (res["L"]["pump"] or res["R"]["pump"]) and not self.al_pump else 0
        out["HOOD_FAN"] = 1 if hood_fan else 0
        out["BUZZER"] = 1 if res["L"]["buzzer"] or res["R"]["buzzer"] or trip else 0
        vat_fault = res["L"]["state"] == FAULT or res["R"]["state"] == FAULT
        out["UNIT_STATE"] = unit_state(trip or vat_fault, enable_cmd, res["L"]["state"], res["R"]["state"])
        out.update(AL_PUMP_OVL=self.al_pump, AL_HOOD_FILTER=self.al_hood_filter, AL_HOOD_AIRFLOW=self.al_hood_air,
                   AL_INTERLOCK=interlock, AL_FIRE=self.al_fire)
        word = 0
        for bit, tag in enumerate(ALARM_BITS):
            out[tag] = 1 if out[tag] else 0
            if out[tag]:
                word |= 1 << bit
        out["ALARM_WORD"] = word
        for tag in PULSES:                     # the PLC clears the pulses it has handled
            out[tag] = 0
        return out
