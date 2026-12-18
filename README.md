# Fryer Simulator — Modbus/TCP dashboard for Schneider M172 PLC

Python desktop application that simulates an **automatic fryer with auto-lift baskets** — modelled on
the **Resfab MB-502ATV** (two 14.4 kW vats, 55 lb of oil each, auto-lift baskets, built-in filtration
with an 8 gal/min pump and a ventless hood with HEPA filter and Ansul fire suppression) — and talks
**Modbus/TCP** to a **Schneider M172** PLC.

It is the sibling of the [HVAC simulator](https://github.com/carlose161/hvac-simulator): same architecture,
same dashboard layout and same console, with its own package (`fryersim`), template, PLC program and tests.
It started in the `fryer_simulator/` folder of that repository and now lives in its own repository.

**Languages:** English (default), Français, Español — switch live from the **Language** menu or the
toolbar selector, without dropping the PLC connection.

![Dashboard](docs/dashboard.png)

## Features

* **Animated synoptic** of the fryer: oil in each vat coloured by temperature with its level,
  heating elements glowing with the heater output, baskets moving with the auto-lift, frying
  bubbles, drain valves, filter pan, oil pump and return valves, ventless hood with HEPA filter,
  blower, interlock and fire system. Each vat has a "controller screen" with its state and the
  cook countdown, and **COOK / CANCEL / FILTER** buttons; **IDLE**, **RESET** and **FRYER ON/OFF** on
  top. Double-click a button or a setpoint (yellow box) to use it.
* **Trend chart** with one panel per unit (°C, %, A, m³/h, Pa, states), 1 min to 1 h window,
  pause and CSV export. Objects are added / removed from the **Objects** menu, the *Chart*
  checkbox of the variables table or the console (`add PUMP_CURRENT`, `remove OIL_LVL_L`).
* **Variables table** to read and write (double-click an RW variable).
* **Command console** (`help` for the list): `start`, `cook L`, `cook R`, `cancel L`, `filter R`,
  `idle`, `reset`, `read OIL_T_L`, `SP_COOK_T_R = 175`, `w SP_COOK_TIME_L 150`, `alarms`, `info VAT_STATE_L`,
  `raw read hr 8960 67`, `shift -1`...
* **Three operating modes**:

| Mode | Purpose |
|---|---|
| **Simulation** | No PLC needed. Starts an internal Modbus virtual PLC with the fryer physics and the same control program as the M172. |
| **Real PLC** | The program is the HMI: reads everything and writes setpoints/commands to the M172. |
| **Real PLC + simulated process (HIL)** | The M172 runs its real control and Python simulates the fryer, writing the measurements to the PLC. Ideal for testing the PLC program without the fryer. |

* **Demo bar** (orange, under the toolbar) for client presentations, in Simulation and HIL:
  * **Heat-up speed** x1 / x2 / x5 / x10 / x20 makes only the oil heating, cooling and recovery
    after a basket drop faster (console `demo 20`). The PLC timers (cook time, filtering, delays) stay
    in real time, so it also works with the real M172 in HIL: at x20 a cold start is ready in about
    40 s instead of 11 min.
  * **Oil** + **Set oil L / Set oil R / Set both** puts the simulated oil straight at a temperature
    (console `preheat L 170`, `preheat` = both vats at their cook setpoint, or `sim oil_t R 150`).
* In Simulation/HIL: **fault injection** and process parameters from the **Simulation** menu or the
  console, and `speed 20` to speed up time (a cold start takes about 12 simulated minutes):

| Fault (`fault <name> on/off`) | What it does | What the PLC shows |
|---|---|---|
| `lift_l`, `lift_r` | Basket lift jammed | E-01BL / E-01BR, vat in Fault |
| `heater_l`, `heater_r` | Heating element open | E-10 temperature not rising |
| `contactor_l`, `contactor_r` | Heater contactor welded: heats non-stop | Hi-limit thermostat trips at 232 °C: E-04 |
| `probe_l`, `probe_r` | Thermocouple open | E-09 probe error |
| `leak_l`, `leak_r` | Oil level drops | Low oil level (heating blocked: fire risk) |
| `pump_clog` | Saturated filter, pump current rises | E-03 pump overloaded |
| `hood_filter` | HEPA filter loading | HEPA warning, then airflow too low: fryer shut off |
| `filters_out` | Hood filters removed | Interlock: fryer cannot run |
| `fire` | Ansul R-102 discharged | Everything off, blower off |

| Parameter (`sim <name> <value>`) | Default | Meaning |
|---|---|---|
| `ambient` | 25 | Kitchen temperature [°C] |
| `load_kg` | 1.5 | Product per basket drop [kg] (0 = empty basket) |
| `product_t` | -18 | Product temperature [°C] (-18 = frozen) |
| `operator` | 1 | Simulated operator opens / closes the drain valves when the screen asks |
| `drain_l`, `drain_r` | 0 | Drain valves by hand when `operator` = 0 |
| `demo_x` | 1 | Demo heat-up speed x1..x20 (same as `demo`; oil only, PLC timers in real time) |
| `hl_reset` | 0 | `sim hl_reset 1` = push the hi-limit reset buttons (oil below 200 °C) |

## Installation

Requires Python 3.10 or newer.

**Windows**: double-click `run_windows.bat` (creates the environment and installs dependencies the first time).

**Linux / macOS**: `./run_linux_mac.sh`

Manual:
```bash
cd fryer-simulator
python -m venv .venv
.venv\Scripts\activate        # Windows   (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
python main.py
```

Options: `python main.py --mode hil --ip 192.168.1.50 --connect --lang es`

**If the window closes or the start fails on Windows:** `run_windows.bat` now stops with the
error on screen and writes everything to `run_log.txt` next to it. You can also open a Command
Prompt in the project folder and type `run_windows.bat` so the window stays open.
If the dependencies fail to install, check the internet connection and use Python 3.10–3.12
(64-bit); the next run retries the installation by itself.

**Offline install (network that blocks pypi.org):** use the offline ZIP, which has a `wheels`
folder with every dependency for Windows 64-bit and Python 3.11 to 3.14. When `run_windows.bat`
finds that folder it installs from it with no internet. To build the folder on a computer that has
internet: `pip download --platform win_amd64 --python-version 3.14 --implementation cp --only-binary=:all: -d wheels -r requirements.txt`
(repeat with your Python version if it is not 3.14).

## Quick start (no PLC)

1. Mode **Simulation**, press **Connect**.
2. Press **Fryer ON** (or type `start`), then choose **Heat-up speed x20** in the orange demo bar
   (or `demo 20`): the hood blower starts, the airflow is proven and both vats heat to 177 °C in
   under a minute. **Set both** jumps both vats straight to the setpoint. (`speed 20` speeds up
   everything, PLC timers included, and only exists in Simulation.)
3. When a vat shows **Ready**, `cook L` (or double-click **COOK**): the basket goes down, the
   countdown runs and the oil temperature drops with the frozen product and recovers.
4. `filter R`: the right vat drains to the filter pan, the pump circulates the oil and refills the
   vat, then it heats again. After `SP_FILTER_BATCHES` cooks (8) a vat refuses to cook until filtered.
5. Try a fault: `fault contactor_l on` → the oil overheats and the hi-limit trips (E-04);
   `fault contactor_l off`, wait until the oil is below 200 °C, `sim hl_reset 1` and `reset`.

## Target architecture

The simulator is the development stand-in for the real fryer. The PLC, the operator touchscreen and
the cloud gateway are the ones that would go into the production fryer: the M172 runs the same
program whether its field side is this simulator or a real MB-502ATV.

```
 Real fryer MB-502ATV                      Cloud → Resfab and customers
 (probes, heaters, motors)                 (dashboard, alarm e-mails)
        │ I/O wiring                                 ▲
        ▼                                            │ encrypted MQTT (TLS) / HTTPS
 ┌──────────────┐  Local Ethernet · Modbus TCP  ┌──────────────┐
 │ M172 PLC     │◄─────────────┬───────────────►│ TM172SIG     │
 │ TM172PDG42R  │              │                │ IIoT gateway │
 └──────────────┘              ▼                └──────────────┘
        ▲               ┌──────────────┐
        │ Modbus TCP    │ ST6400 HMI   │
        │ (development) │ operator     │
 ┌──────────────┐       └──────────────┘
 │ Simulator PC │  takes the place of the fryer during development
 └──────────────┘
```

| Device | Role | Status |
|---|---|---|
| **M172 Performance TM172PDG42R** | Controls the fryer. 42 I/O: 12 digital inputs (buttons, basket limit switches, oil level), 12 analog inputs (PT1000/NTC probes, 4-20 mA, 0-10 V), 12 relay outputs (heater contactors, lift motors, pump, valves), 6 analog outputs. Ethernet (Modbus TCP, BACnet IP, web server), 2 × RS485, CAN, USB, 24 V supply. Expansion modules if a fryer needs more points. | Program in `plc/` (not yet compiled in Machine Expert) |
| **ST6400 touchscreen** | Operator HMI, on the same Ethernet network as the M172. | Planned |
| **TM172SIG gateway** | Secure IIoT gateway of the M172 family: 2 × Ethernet, RS485, USB, memory card, HTTPS web pages, MQTT over TLS to the cloud, SMTPS alarm e-mails, FTPS, SNMP v3, NTP, Modbus TCP. Programmed with EcoStruxure Machine Expert – HVAC. | Planned; cloud platform to be chosen with Resfab |
| **Simulator PC** (this program) | Plays the fryer: answers the M172 with the same measurements and takes the same commands as the real one (HIL mode). | Working |

Data the cloud dashboard could follow per fryer: oil temperature per vat, baskets cooked per day
and per restaurant, filtrations and oil wear, alarms and faults (for maintenance before a failure).

Roadmap: 1. live demo (simulator + M172 + ST6400) → 2. pilot model (choose sensors and I/O of one
fryer) → 3. prototype on a real fryer → 4. cloud (TM172SIG + dashboard).

## Connecting to the M172

1. On the M172 load the program of the `plc/` folder and create its 67 **Status Variables**
   (ready-to-import file `plc/status_variables_m172.csv`). They are holding registers
   **8960 to 9026, contiguous**. Step by step: [`plc/README.md`](plc/README.md).
2. In the simulator choose **Real PLC + simulated process (HIL)** (or **Real PLC** if the fryer is
   real), enter the IP, port 502 and unit 1, and press **Connect**.
3. `raw read hr 8960 67` in the console shows the raw registers; `PLC_HEARTBEAT` (8995) must go up
   1 per second.
4. The M172 answers table address N at Modbus address N-1, so the template has
   `plc_address_shift: -1` (only on the wire to a real PLC). If readings still look shifted by one
   position, try `shift 0` in the console and set that value in `templates/fryer_mb502_m172.yaml`.

The full Modbus map is in [`docs/SIGNAL_STANDARD.md`](docs/SIGNAL_STANDARD.md) (also as CSV:
`docs/modbus_map_fryer_mb502.csv`, or **File → Export Modbus map**).

## Structure

```
main.py                         application entry point
templates/fryer_mb502_m172.yaml signal standard (single source of the Modbus map, translated labels)
fryersim/i18n.py                translations (English / French / Spanish)
fryersim/signals.py             template loading, scaling and Modbus encoding
fryersim/modbus_link.py         Modbus/TCP client (pymodbus)
fryersim/engine.py              communication loop, modes, history
fryersim/commands.py            console interpreter
fryersim/mbserver.py            minimal Modbus/TCP server (virtual PLC)
fryersim/fakeplc.py             virtual PLC = server + model  (python -m fryersim.fakeplc)
fryersim/models/fryer.py        fryer physics + reference control (same logic as the PLC program)
fryersim/gui/                   main window, synoptic and trends
plc/                            M172 program in Structured Text + Status Variables import file
tools/export_status_variables.py  regenerates plc/status_variables_m172.csv from the template
docs/                           signal standard for the PLC programmer, dashboard screenshot
tests/                          automated tests (python -m pytest tests)
```

## Standalone virtual PLC

To test another SCADA or Modbus client against the simulated fryer:
```bash
python -m fryersim.fakeplc --port 5020 --speed 5
```

## Model notes

Figures from the Resfab spec sheet and manual: 2 × 14.4 kW heaters, 2 × 55 lb (25 kg) of oil,
8 gal/min filter pump with a 6 A overload threshold, 500 CFM (850 m³/h) ventless hood, hi-limit
thermostat, idle mode, forced filtering by number of batches, error codes E-01, E-03, E-04, E-09,
E-10. Simplifications: one full-size basket per vat (the real fryer can also use two half
baskets), the HACCP / oil logs, recipes, polishing and boil-out procedures of the touchscreen are not
simulated, and the thermal behaviour (oil heat capacity, losses, product load) is approximate.

## Adding a language

Add the code to `LANGUAGES` in `fryersim/i18n.py`, add that key to every entry of `TEXT`,
and to the `name`, `groups` and `enum` labels of the template.
