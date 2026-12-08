# Signal standard — automatic fryer MB-502ATV (M172 profile)

Single source: `templates/fryer_mb502_m172.yaml`. The Status Variables import file
(`plc/status_variables_m172.csv`) is generated from it with `python tools/export_status_variables.py`,
and the tests (`python -m pytest tests`) check that the PLC program (`plc/st/GVL_Modbus.st`) and that
file still match the template.

## Conventions

* **All variables are holding registers** (FC03 read, FC06/FC16 write), as the M172 publishes its
  Status Variables. A `BOOL` takes a whole register (0 / 1). No coils, no input registers.
* **Contiguous from 8960 to 9026, no gaps**, in the order of the Status Variables table. The
  simulator reads all 67 registers with a single request.
* `INT16` / `UINT16` with a scale: engineering value = raw × scale (`1772` × 0.1 = 177.2 °C).
* **Owner** says who writes each register:
  * `process`: the fryer itself (sensors, field switches). In HIL mode the Python process model writes them.
  * `hmi`: the operator (setpoints, commands), written by the simulator.
  * `plc`: the PLC control program (outputs, states, alarms).
* **Pulse** commands (`CMD_COOK_L`, `CMD_FILTER_R`, `CMD_ALARM_RESET`...): the HMI writes 1, the PLC
  handles it and writes it back to 0 in the same cycle.
* `HMI_HEARTBEAT` is incremented every second by the simulator; if it stops for 10 s the PLC stops
  heating (bit 15 of `ALARM_WORD`). `PLC_HEARTBEAT` is incremented every second by the PLC.

## Blocks

| Addresses | Block | Written by |
|---|---|---|
| 8960 – 8969 | Measurements (oil temperatures and levels, baskets, filter pan, pump, hood) | process |
| 8970 – 8975 | Digital field inputs (drain valves, hi-limits, hood filters, fire system) | process |
| 8976 – 8984 | Setpoints and HMI heartbeat | hmi |
| 8985 – 8995 | Outputs and states (vat states, heaters, timers, batches, fryer state, alarm word) | plc |
| 8996 – 9004 | Commands (fryer ON, cook, cancel, filter, idle, reset) | hmi |
| 9005 – 9011 | Digital outputs (lifts, return valves, pump, hood blower, buzzer) | plc |
| 9012 – 9026 | Alarms (manufacturer error codes E-01 … E-10 where they exist) | plc |

## Vat states (`VAT_STATE_L`, `VAT_STATE_R`)

| Value | State | What happens |
|---|---|---|
| 0 | Off | Fryer OFF or common trip (fire, hood airflow, filters out, HMI lost) |
| 1 | Heating | Heater PI to the cook setpoint; a COOK pressed now starts automatically when ready |
| 2 | Ready | At temperature (≥ SP − 2 °C), waiting for COOK |
| 3 | Cooking | Basket down; countdown runs while the basket is in the oil |
| 4 | Done | Basket up, buzzer 5 s, batch counter + 1 |
| 5 | Idle | Idle setpoint (CMD_IDLE, or automatically `SP_IDLE_DELAY` min after the last cook) |
| 6 | Draining | Heaters off, operator opens the drain valve (oil to the filter pan) |
| 7 | Filtering | Pump circulates the oil through the filter for `SP_FILTER_TIME` |
| 8 | Refilling | Operator closes the drain, pump refills the vat to ≥ 97 % |
| 9 | Fault | Hi-limit, probe, no-heat or lift alarm; needs `CMD_ALARM_RESET` |

Forced filtering: when `BATCH_CNT_x` reaches `SP_FILTER_BATCHES` a new cook is refused until the vat
is filtered. Only one vat can use the filter pump at a time.

## ALARM_WORD bits

| Bit | Alarm | Bit | Alarm |
|---|---|---|---|
| 0 | AL_HI_LIMIT_L (E-04) | 8 | AL_LIFT_L (E-01BL) |
| 1 | AL_HI_LIMIT_R (E-04) | 9 | AL_LIFT_R (E-01BR) |
| 2 | AL_LOW_OIL_L | 10 | AL_PUMP_OVL (E-03) |
| 3 | AL_LOW_OIL_R | 11 | AL_HOOD_FILTER (warning) |
| 4 | AL_PROBE_L (E-09) | 12 | AL_HOOD_AIRFLOW (trip) |
| 5 | AL_PROBE_R (E-09) | 13 | AL_INTERLOCK (trip) |
| 6 | AL_NO_HEAT_L (E-10) | 14 | AL_FIRE (trip) |
| 7 | AL_NO_HEAT_R (E-10) | 15 | HMI communication lost (PLC only) |

## Full map

| Address | Tag | Description | Type | Scale | Unit | Access | Owner | Range | Default | Values |
|---|---|---|---|---|---|---|---|---|---|---|
| 8960 | `OIL_T_L` | Left vat oil temperature | INT16 | x0.1 | degC | R | process | -20 .. 260 |  |  |
| 8961 | `OIL_T_R` | Right vat oil temperature | INT16 | x0.1 | degC | R | process | -20 .. 260 |  |  |
| 8962 | `OIL_LVL_L` | Left vat oil level | UINT16 | x0.1 | % | R | process | 0 .. 100 |  |  |
| 8963 | `OIL_LVL_R` | Right vat oil level | UINT16 | x0.1 | % | R | process | 0 .. 100 |  |  |
| 8964 | `BSKT_POS_L` | Left basket position (0 up, 100 in oil) | UINT16 | x0.1 | % | R | process | 0 .. 100 |  |  |
| 8965 | `BSKT_POS_R` | Right basket position (0 up, 100 in oil) | UINT16 | x0.1 | % | R | process | 0 .. 100 |  |  |
| 8966 | `PAN_LVL` | Filter pan oil level | UINT16 | x0.1 | % | R | process | 0 .. 100 |  |  |
| 8967 | `PUMP_CURRENT` | Oil pump current | UINT16 | x0.1 | A | R | process | 0 .. 20 |  |  |
| 8968 | `HOOD_AIRFLOW` | Ventless hood airflow | UINT16 |  | m3/h | R | process | 0 .. 2000 |  |  |
| 8969 | `HOOD_FILTER_DP` | HEPA filter differential pressure | UINT16 |  | Pa | R | process | 0 .. 2000 |  |  |
| 8970 | `DRAIN_OPEN_L` | Left drain valve open | BOOL |  |  | R | process |  |  |  |
| 8971 | `DRAIN_OPEN_R` | Right drain valve open | BOOL |  |  | R | process |  |  |  |
| 8972 | `HL_TRIP_L` | Left hi-limit thermostat tripped | BOOL |  |  | R | process |  |  |  |
| 8973 | `HL_TRIP_R` | Right hi-limit thermostat tripped | BOOL |  |  | R | process |  |  |  |
| 8974 | `HOOD_FILTERS_IN` | Hood filters in place (interlock) | BOOL |  |  | R | process |  |  |  |
| 8975 | `FIRE_DISCHARGED` | Fire suppression discharged | BOOL |  |  | R | process |  |  |  |
| 8976 | `SP_COOK_T_L` | Left vat cook temperature | INT16 | x0.1 | degC | RW | hmi | 120 .. 200 | 177 |  |
| 8977 | `SP_COOK_T_R` | Right vat cook temperature | INT16 | x0.1 | degC | RW | hmi | 120 .. 200 | 177 |  |
| 8978 | `SP_COOK_TIME_L` | Left vat cook time | UINT16 |  | s | RW | hmi | 10 .. 1800 | 180 |  |
| 8979 | `SP_COOK_TIME_R` | Right vat cook time | UINT16 |  | s | RW | hmi | 10 .. 1800 | 210 |  |
| 8980 | `SP_IDLE_T` | Idle temperature | INT16 | x0.1 | degC | RW | hmi | 90 .. 180 | 121 |  |
| 8981 | `SP_IDLE_DELAY` | Auto idle after last cook | UINT16 |  | min | RW | hmi | 1 .. 60 | 10 |  |
| 8982 | `SP_FILTER_BATCHES` | Batches before forced filtering | UINT16 |  |  | RW | hmi | 1 .. 99 | 8 |  |
| 8983 | `SP_FILTER_TIME` | Filtering (oil circulation) time | UINT16 |  | s | RW | hmi | 30 .. 900 | 120 |  |
| 8984 | `HMI_HEARTBEAT` | HMI heartbeat | UINT16 |  |  | RW | hmi |  |  |  |
| 8985 | `VAT_STATE_L` | Left vat state | UINT16 |  |  | R | plc |  |  | 0=Off, 1=Heating, 2=Ready, 3=Cooking, 4=Done, 5=Idle, 6=Draining, 7=Filtering, 8=Refilling, 9=Fault |
| 8986 | `VAT_STATE_R` | Right vat state | UINT16 |  |  | R | plc |  |  | 0=Off, 1=Heating, 2=Ready, 3=Cooking, 4=Done, 5=Idle, 6=Draining, 7=Filtering, 8=Refilling, 9=Fault |
| 8987 | `HEAT_OUT_L` | Left heater output (14.4 kW) | UINT16 | x0.1 | % | R | plc | 0 .. 100 |  |  |
| 8988 | `HEAT_OUT_R` | Right heater output (14.4 kW) | UINT16 | x0.1 | % | R | plc | 0 .. 100 |  |  |
| 8989 | `COOK_REMAIN_L` | Left cook time remaining | UINT16 |  | s | R | plc | 0 .. 1800 |  |  |
| 8990 | `COOK_REMAIN_R` | Right cook time remaining | UINT16 |  | s | R | plc | 0 .. 1800 |  |  |
| 8991 | `BATCH_CNT_L` | Left batches since last filtering | UINT16 |  |  | R | plc |  |  |  |
| 8992 | `BATCH_CNT_R` | Right batches since last filtering | UINT16 |  |  | R | plc |  |  |  |
| 8993 | `UNIT_STATE` | Fryer state | UINT16 |  |  | R | plc |  |  | 0=Off, 1=Heating, 2=Ready, 3=Cooking, 4=Filtering, 5=Idle, 9=Fault |
| 8994 | `ALARM_WORD` | Alarm word (bits) | UINT16 |  |  | R | plc |  |  |  |
| 8995 | `PLC_HEARTBEAT` | PLC heartbeat | UINT16 |  |  | R | plc |  |  |  |
| 8996 | `CMD_ENABLE` | Fryer ON command | BOOL |  |  | RW | hmi |  |  |  |
| 8997 | `CMD_COOK_L` | Start cook left (pulse) | BOOL |  |  | RW | hmi |  |  | pulse (PLC writes 0) |
| 8998 | `CMD_COOK_R` | Start cook right (pulse) | BOOL |  |  | RW | hmi |  |  | pulse (PLC writes 0) |
| 8999 | `CMD_CANCEL_L` | Cancel left (pulse) | BOOL |  |  | RW | hmi |  |  | pulse (PLC writes 0) |
| 9000 | `CMD_CANCEL_R` | Cancel right (pulse) | BOOL |  |  | RW | hmi |  |  | pulse (PLC writes 0) |
| 9001 | `CMD_FILTER_L` | Start filtering left (pulse) | BOOL |  |  | RW | hmi |  |  | pulse (PLC writes 0) |
| 9002 | `CMD_FILTER_R` | Start filtering right (pulse) | BOOL |  |  | RW | hmi |  |  | pulse (PLC writes 0) |
| 9003 | `CMD_IDLE` | Idle mode toggle (pulse) | BOOL |  |  | RW | hmi |  |  | pulse (PLC writes 0) |
| 9004 | `CMD_ALARM_RESET` | Alarm reset (pulse) | BOOL |  |  | RW | hmi |  |  | pulse (PLC writes 0) |
| 9005 | `LIFT_DOWN_L` | Left basket lift down | BOOL |  |  | R | plc |  |  |  |
| 9006 | `LIFT_DOWN_R` | Right basket lift down | BOOL |  |  | R | plc |  |  |  |
| 9007 | `RET_VALVE_L` | Oil return valve left | BOOL |  |  | R | plc |  |  |  |
| 9008 | `RET_VALVE_R` | Oil return valve right | BOOL |  |  | R | plc |  |  |  |
| 9009 | `PUMP_RUN` | Filter oil pump | BOOL |  |  | R | plc |  |  |  |
| 9010 | `HOOD_FAN` | Ventless hood blower | BOOL |  |  | R | plc |  |  |  |
| 9011 | `BUZZER` | Buzzer | BOOL |  |  | R | plc |  |  |  |
| 9012 | `AL_HI_LIMIT_L` | E-04 Left high temperature limit reached | BOOL |  |  | R | plc |  |  |  |
| 9013 | `AL_HI_LIMIT_R` | E-04 Right high temperature limit reached | BOOL |  |  | R | plc |  |  |  |
| 9014 | `AL_LOW_OIL_L` | Left oil level low (fire risk) | BOOL |  |  | R | plc |  |  |  |
| 9015 | `AL_LOW_OIL_R` | Right oil level low (fire risk) | BOOL |  |  | R | plc |  |  |  |
| 9016 | `AL_PROBE_L` | E-09 Left temperature probe error | BOOL |  |  | R | plc |  |  |  |
| 9017 | `AL_PROBE_R` | E-09 Right temperature probe error | BOOL |  |  | R | plc |  |  |  |
| 9018 | `AL_NO_HEAT_L` | E-10 Left temperature not rising (no heat) | BOOL |  |  | R | plc |  |  |  |
| 9019 | `AL_NO_HEAT_R` | E-10 Right temperature not rising (no heat) | BOOL |  |  | R | plc |  |  |  |
| 9020 | `AL_LIFT_L` | E-01BL Left auto-lift basket problem | BOOL |  |  | R | plc |  |  |  |
| 9021 | `AL_LIFT_R` | E-01BR Right auto-lift basket problem | BOOL |  |  | R | plc |  |  |  |
| 9022 | `AL_PUMP_OVL` | E-03 Oil pump overloaded (clean the filter) | BOOL |  |  | R | plc |  |  |  |
| 9023 | `AL_HOOD_FILTER` | Hood HEPA filter needs replacement | BOOL |  |  | R | plc |  |  |  |
| 9024 | `AL_HOOD_AIRFLOW` | Hood airflow too low (fryer shut off) | BOOL |  |  | R | plc |  |  |  |
| 9025 | `AL_INTERLOCK` | Hood filters not installed (interlock) | BOOL |  |  | R | plc |  |  |  |
| 9026 | `AL_FIRE` | Fire suppression system discharged | BOOL |  |  | R | plc |  |  |  |
