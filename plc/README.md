# M172 PLC program — automatic fryer control (Structured Text)

**IEC 61131-3 Structured Text** program for the **Schneider M172** with
**EcoStruxure Machine Expert – HVAC**. The PLC does **only control and Modbus/TCP communication**.
The fryer is played by the Python simulator in **"Real PLC + simulated process (HIL)"** mode:
it reads the PLC outputs (heaters, lifts, pump, valves, hood blower) and writes the measurements
(oil temperatures and levels, basket positions, pump current, hood airflow...).

```
   Python simulator  (Modbus/TCP CLIENT)                    M172  (Modbus/TCP SERVER, port 502)
   ─────────────────────────────────────                    ───────────────────────────────────
   fryer physical model ── measurements 8960..8975 ──►      P000_Main (cyclic task, 100 ms)
   HMI: setpoints       ── 8976..8984 ─────────────────►      ├─ P100_Initialisation (1st cycle)
   HMI: commands        ── 8996..9004 ─────────────────►      ├─ P200_Read_Inputs
                                                              ├─ P300_Fryer_Control ─ P310..P350
   synoptic + trends    ◄── outputs/states 8985..8995 ──      │     (P330 / P340: one FB_Vat each)
                        ◄── outputs/alarms 9005..9026 ──      └─ P400_Write_Outputs
```

## Files

Each part of the program is in its own file, named with its number prefix. IEC 61131-3
identifiers cannot start with a digit, so the program inside each file adds a **`P`** in front:
file `330_Vat_Left.st` → program `P330_Vat_Left`.

| File | Program | What it does | Called by |
|---|---|---|---|
| `st/000_Main.st` | `P000_Main` | Main program: calls 100 → 200 → 300 → 400 | **the task** |
| `st/100_Initialisation.st` | `P100_Initialisation` | Variable initialisation, default setpoints | P000 (first cycle only) |
| `st/200_Read_Inputs.st` | `P200_Read_Inputs` | Modbus (or physical) inputs → internal variables, HMI watchdog | P000 |
| `st/300_Fryer_Control.st` | `P300_Fryer_Control` | Fryer control: calls 310 → 350 | P000 |
| `st/310_Heartbeat.st` | `P310_Heartbeat` | PLC heartbeat, +1 per second | P300 |
| `st/320_Safety.st` | `P320_Safety` | Hood blower and airflow, HEPA filter, interlock, fire system, pump overload, common trip | P300 |
| `st/330_Vat_Left.st` | `P330_Vat_Left` | Left vat (one `FB_Vat` instance) | P300 |
| `st/340_Vat_Right.st` | `P340_Vat_Right` | Right vat (one `FB_Vat` instance) | P300 |
| `st/350_Common.st` | `P350_Common` | Filter pump, buzzer, fryer state, alarm word | P300 |
| `st/400_Write_Outputs.st` | `P400_Write_Outputs` | Internal variables → Modbus (or physical) outputs, clears the pulses | P000 |
| `st/FB_Vat.st` | `FB_Vat` (function block) | One vat: sequence, heater PI, auto-lift, cook timer, filtering, vat alarms | P330, P340 |
| `st/FB_PI.st` | `FB_PI` (function block) | PI controller with anti-windup | FB_Vat |
| `st/GVL_Fryer.st` | — | Internal global variables and tuning constants | all |
| `st/GVL_Modbus.st` | — | The 67 Modbus variables (name, type, address) | P100, P200, P400 |
| `status_variables_m172.csv` | — | The same list in the Machine Expert HVAC Status Variables import format | — |

The program only uses standard functions (`LIMIT`, `MAX`, `INT_TO_REAL`, `REAL_TO_UINT`...) and
needs no Schneider library. Timers are second counters, so it does not depend on `TON` either.
All thresholds, times and gains are constants in `GVL_Fryer.st`, to tune without touching the logic.

Only P200 reads the Modbus variables (P100 writes the default setpoints) and only P400 writes them.
The control works on the internal variables of `GVL_Fryer` in engineering units (°C, %, s, A), so it
does not change when the fryer moves from Modbus (simulator) to physical I/O.

## Status Variables (Modbus addresses)

On the M172, **only Status Variables are published over Modbus**, always as **holding registers**,
and Machine Expert HVAC assigns them addresses starting at **8960**. A `BOOL` takes a whole register
(0 / 1); there are no coils. The 67 variables are **contiguous from 8960 to 9026** in this order:

| Addresses | Block | Written by |
|---|---|---|
| 8960 – 8969 | Measurements (OIL_T_L ... HOOD_FILTER_DP) | Simulator (process model) |
| 8970 – 8975 | Digital field inputs (DRAIN_OPEN_L ... FIRE_DISCHARGED) | Simulator (process model) |
| 8976 – 8984 | Setpoints (SP_COOK_T_L ... SP_FILTER_TIME, HMI_HEARTBEAT) | Simulator (HMI) |
| 8985 – 8995 | Outputs and states (VAT_STATE_L ... PLC_HEARTBEAT) | PLC |
| 8996 – 9004 | Commands (CMD_ENABLE, CMD_COOK_L ... CMD_ALARM_RESET) | Simulator (HMI) |
| 9005 – 9011 | Digital outputs (LIFT_DOWN_L ... BUZZER) | PLC |
| 9012 – 9026 | Alarms (AL_HI_LIMIT_L ... AL_FIRE) | PLC |

Full table: [`../docs/SIGNAL_STANDARD.md`](../docs/SIGNAL_STANDARD.md).

## Steps in EcoStruxure Machine Expert – HVAC

> Menu names may differ slightly between versions. This code has not been compiled in
> Machine Expert HVAC yet; it is standard ST and its logic was tested in closed loop against the
> simulator's fryer model (see "How it was tested").

1. **New project** with your M172 reference (it must have an **Ethernet** port). In the controller
   configuration set the PLC's **fixed IP** and check that the **Modbus TCP** server is enabled on
   port **502**.
2. **Status Variables** (*Resources* tab → *Status Variables*): **import**
   `status_variables_m172.csv` (same format as the table export of Machine Expert HVAC: quoted
   fields, comma separated). If your version does not import, create the 67 variables by hand in
   the order of the file, with the same **Name**, **IEC type** and **ReadOnly**; then press
   **Recalc** and check that the addresses go from **8960 to 9026** with no gaps.
   `Default value` is the raw register (e.g. 1770 = 177.0 °C).
3. **Global variables**: create the variables of `GVL_Fryer.st`. Those under `VAR_GLOBAL CONSTANT`
   as constants with their value (or as normal globals with that initial value).
4. **Function blocks** in ST: first `FB_PI`, then `FB_Vat` (it uses `FB_PI`). Enter the
   `VAR_INPUT`, `VAR_OUTPUT` and `VAR` variables in the block's variable table and paste the code
   (from the first statement to just before `END_FUNCTION_BLOCK`) into the editor.
5. **Programs** in ST: create the 11 programs `P000_Main` ... `P400_Write_Outputs`, one per file.
   For each one, paste the body (between `PROGRAM ...` and `END_PROGRAM`). `P330` and `P340` also
   have a local variable `fbVat : FB_Vat` to declare in their table.
   If the editor accepts text declarations, you can paste each file as it is.
6. **Task**: assign **only `P000_Main`** to the **cyclic (Timed)** task with a period of
   **100 ms**. If you use another period, change the constant `T_CYCLE` (in seconds) in `GVL_Fryer`.
7. **Build**, **download** with *Download all* and put the PLC in **Run**.

**If the compiler does not allow a program to call another program:** IEC 61131-3 does not
require it, although most tools allow it. In that case either assign the programs directly to the
cyclic task in the order P100, P200, P310 ... P350, P400, wrapping the body of P100 in
`IF NOT bInitDone THEN ... END_IF;`, or turn the P-programs into function blocks.
Send me the error message and I will adapt it.

## Testing with the simulator (HIL)

1. On the PC, start the simulator: double-click **`run_windows.bat`** (or `python main.py`).
2. Mode **"Real PLC + simulated process (HIL)"**, the M172 IP, port **502**, unit **1**, **Connect**.
3. In the simulator console:
   * `raw read hr 8960 67` → shows all 67 registers; `PLC_HEARTBEAT` (8995) must go up 1 per second.
   * `start` → the hood blower starts, then both vats heat (`speed` is only for Simulation mode;
     in HIL the time is real, a cold start takes about 12 minutes).
   * `cook L`, `filter R`, `SP_COOK_T_R = 175`...
   * `fault lift_r on` and `cook R` → E-01BR, right vat in **Fault**; `fault lift_r off` and `reset`.
   * `fault contactor_l on` → hi-limit E-04. In HIL the hi-limit button of the simulated fryer is
     pushed with `sim hl_reset 1` (oil below 200 °C), then `reset`.
4. **Address shift of one.** On site the M172 answered table address N at Modbus protocol address
   N-1 (a write to 8984 landed on 8985), so the template has `plc_address_shift: -1`: the simulator
   keeps the table addresses (8960...) everywhere, including `raw read` / `raw write`, and subtracts 1
   only on the wire to a real PLC. If on your controller every value appears one register late
   instead, set it to `0` (or try it live with the console command `shift 0`). Check with
   `PLC_HEARTBEAT`: it must go up 1 per second in its own row.

## What the program does

**100 Initialisation** (first cycle): clears states, alarms and timers. If the setpoints are 0 (PLC
just started), writes the defaults: cook 177 °C (350 °F), cook time 180 s left / 210 s right,
idle 121 °C (250 °F) after 10 min, forced filtering every 8 batches, 120 s filtering.

**200 Read inputs**: registers → engineering units, setpoints limited to their range, commands
and `HMI_HEARTBEAT` watchdog (10 s). With `bUseModbusInputs := FALSE` physical I/O would be used
(commented placeholder for thermocouples and switches).

**300 Fryer control** (same logic as the simulator's virtual PLC):
* **310 Heartbeat**: `PLC_HEARTBEAT` +1 per second.
* **320 Safety**: the hood blower runs while the fryer is ON; heating is only allowed with the
  airflow proven (≥ 500 m³/h). Airflow too low for 10 s (after 15 s of blower) → fryer shut off
  (latched). HEPA dP > 450 Pa → filter warning. Hood filters missing → interlock. Fire system
  discharged → everything off including the blower. Pump current > 6 A for 15 s → E-03, pump stops.
  Lost HMI heartbeat → heating stops.
* **330 / 340 Vats** (`FB_Vat`): Off → Heating → Ready → Cooking (basket down, countdown while the
  basket is in the oil) → Done (basket up, buzzer, batch + 1) → Ready; auto idle after
  `SP_IDLE_DELAY`; filtering Draining → Filtering → Refilling → Heating (only one vat at a time, the
  pump is shared); forced filtering after `SP_FILTER_BATCHES`. Heater PI (Kp 8 %/°C, Ti 120 s).
  Vat alarms: hi-limit E-04 (from the thermostat input), probe E-09 (< -20 or > 260 °C),
  no heat E-10 (full heat 180 s with less than 5 °C rise), lift E-01 (position not reached in 10 s),
  low oil (< 80 %, blocks heating and cooking).
* **350 Common**: pump = a vat is filtering and no overload; buzzer; fryer state Off / On / Fault;
  alarm word (bits listed in `350_Common.st`).

**400 Write outputs**: outputs to scaled registers, states and alarms, and every pulse command
handled in the cycle written back to 0. Commented placeholder for the physical outputs (heater
contactors time-proportioned, lift motors, pump, valves, blower, buzzer).

## What may change with your M172 model

* **Ethernet**: not every M172 reference has it built in; check that yours does.
* **Addresses**: 8960 is the default start of the Status Variables; if your version assigns others,
  adjust `address_offset` in the simulator template (the order is what matters).
* **Types**: if your version does not accept `UINT` or `WORD` as Status Variables, use `INT`
  (all values fit) and change the matching conversion.
* **I/O count**: a real MB-502 needs two thermocouple inputs, about 9 digital inputs and 9 digital
  outputs (two heater contactors, two lift motors up/down, pump, two return valves, blower,
  buzzer); check that your M172 reference (or an expansion) has them.

## How it was tested

`tests/test_plc_st.py` translates the ST files to Python (`tests/st_subset.py`) and runs `P000_Main`
every 100 ms in closed loop with the simulator's fryer model: default setpoints, cold start with
the hood first and heating to 177 °C, a cook cycle on the left vat (basket down, countdown, oil
temperature drop and recovery, batch counter), filtering of the right vat (drain, filter, refill,
pump busy for the other vat), forced filtering, welded contactor → hi-limit E-04 → reset, jammed
lift E-01BR, clogged HEPA filter → warning → airflow trip, fire system, fryer OFF and loss of the
HMI heartbeat. It also checks that every program is called and that the Status Variables, the CSV
import file and the simulator template match. Run it with
`python -m pytest tests/test_plc_st.py -s` to see each step.
This validates the logic but **does not replace compiling in Machine Expert HVAC**.

### If the import stops before 9026

Machine Expert HVAC can stop importing at a row whose text it does not accept, with no error. The
exporter now writes only letters, digits, spaces and `( ) . - _ =` in the Description and Note
columns. If a table was already imported only up to 9002, import
`status_variables_m172_part2_9003_9026.csv` to add the missing rows 9003 to 9026 without
touching the ones already there.

### Write refused with exception 04 (`FC06 8984: ExceptionResponse(... exception_code=4)`)

The M172 answers a Modbus write with exception 04 (slave device failure) when it does not accept
the value for that Status Variable. Check in the Status Variables table of Machine Expert HVAC:

1. **Min / Max**: an empty range can be taken as 0..0, so any value other than 0 is refused. The
   CSV now fills every row with the full range of its type (BOOL 0..1, UINT 0..65535,
   INT -32768..32767). Re-import it or type those limits by hand.
2. **ReadOnly**: every row "written by simulator" must have ReadOnly = False. Only the rows
   "written by PLC" are True.
3. The application is built, downloaded and the controller is in **Run** after the change
   (a Status Variable change needs a new download).
4. Test one write from the console: `raw write hr 8984 1`, then `raw read hr 8984 1`.
5. A one-register address shift also gives exception 04: the write lands on the next row, which is
   ReadOnly. See `plc_address_shift` above.

### Demo speed and the PI controller

The simulator's demo speed (x1..x20) makes the oil heat x20 faster while the PLC runs in real time.
`FB_PI` keeps the integral inside the output range (`I = LIMIT(Lo, I, Hi)` after the usual anti-windup
limit), so a long saturation during the cold start cannot wind the integral far negative: the oil
reaches the setpoint without a slow crawl at high demo speeds, and the behaviour at x1 is the same.
Download the updated `FB_PI` to the M172 to use the demo speed in HIL.
