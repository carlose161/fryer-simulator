(* =============================================================================
   P200_Read_Inputs  -  Read inputs into internal variables
   -----------------------------------------------------------------------------
   Modbus registers -> engineering units (1772 -> 177.2 degC), setpoints
   limited to their valid range, commands and HMI communication watchdog.
   ============================================================================= *)
PROGRAM P200_Read_Inputs

(* ---------- Process measurements and field inputs ---------- *)
IF bUseModbusInputs THEN
    (* Written by the Python simulator (HIL mode) *)
    rOilTL       := INT_TO_REAL(OIL_T_L) * 0.1;
    rOilTR       := INT_TO_REAL(OIL_T_R) * 0.1;
    rLvlL        := UINT_TO_REAL(OIL_LVL_L) * 0.1;
    rLvlR        := UINT_TO_REAL(OIL_LVL_R) * 0.1;
    rPosL        := UINT_TO_REAL(BSKT_POS_L) * 0.1;
    rPosR        := UINT_TO_REAL(BSKT_POS_R) * 0.1;
    rPanLvl      := UINT_TO_REAL(PAN_LVL) * 0.1;
    rPumpCurrent := UINT_TO_REAL(PUMP_CURRENT) * 0.1;
    rHoodAirflow := UINT_TO_REAL(HOOD_AIRFLOW);
    rHoodDp      := UINT_TO_REAL(HOOD_FILTER_DP);
    bDrainL      := DRAIN_OPEN_L;
    bDrainR      := DRAIN_OPEN_R;
    bHlTripL     := HL_TRIP_L;
    bHlTripR     := HL_TRIP_R;
    bFiltersIn   := HOOD_FILTERS_IN;
    bFireDischarged := FIRE_DISCHARGED;
END_IF;
(* ===== PHYSICAL I/O (real fryer, bUseModbusInputs = FALSE) =====
   Read the M172 inputs here, e.g.:
     IF NOT bUseModbusInputs THEN
         rOilTL := AI_OIL_T_L;   rOilTR := AI_OIL_T_R;   (thermocouple / RTD modules)
         bDrainL := DI_DRAIN_L;  bHlTripL := NOT DI_HL_OK_L;   ...
     END_IF;
   (the AI_/DI_ names depend on the I/O configuration of your M172) *)

(* ---------- Setpoints from the HMI / simulator, limited to their range ---------- *)
rSpCookTL        := LIMIT(120.0, INT_TO_REAL(SP_COOK_T_L) * 0.1, 200.0);
rSpCookTR        := LIMIT(120.0, INT_TO_REAL(SP_COOK_T_R) * 0.1, 200.0);
rSpCookTimeL     := LIMIT(10.0, UINT_TO_REAL(SP_COOK_TIME_L), 1800.0);
rSpCookTimeR     := LIMIT(10.0, UINT_TO_REAL(SP_COOK_TIME_R), 1800.0);
rSpIdleT         := LIMIT(90.0, INT_TO_REAL(SP_IDLE_T) * 0.1, 180.0);
rSpIdleDelay     := LIMIT(1.0, UINT_TO_REAL(SP_IDLE_DELAY), 60.0);
rSpFilterBatches := LIMIT(1.0, UINT_TO_REAL(SP_FILTER_BATCHES), 99.0);
rSpFilterTime    := LIMIT(30.0, UINT_TO_REAL(SP_FILTER_TIME), 900.0);

(* ---------- Commands (all but CMD_ENABLE are pulses, cleared by P400) ---------- *)
bEnableCmd := CMD_ENABLE;
bCookL     := CMD_COOK_L;
bCookR     := CMD_COOK_R;
bCancelL   := CMD_CANCEL_L;
bCancelR   := CMD_CANCEL_R;
bFilterL   := CMD_FILTER_L;
bFilterR   := CMD_FILTER_R;
bIdleCmd   := CMD_IDLE;
bResetCmd  := CMD_ALARM_RESET;

(* ---------- Communication watchdog: the simulator increments HMI_HEARTBEAT every second ---------- *)
IF HMI_HEARTBEAT <> uLastHmiHb THEN
    uLastHmiHb := HMI_HEARTBEAT;
    tComm := 0.0;
ELSIF tComm < COMM_TIMEOUT THEN
    tComm := tComm + T_CYCLE;
END_IF;
bCommLost := bCommWatchdogEn AND tComm >= COMM_TIMEOUT;

END_PROGRAM
