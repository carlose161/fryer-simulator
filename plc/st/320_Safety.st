(* =============================================================================
   P320_Safety  -  Ventless hood, fire suppression, interlock, pump overload
   -----------------------------------------------------------------------------
   * Hood blower runs while the fryer is ON (stops if the Ansul system fired).
   * Heating is only allowed with the hood airflow proven (>= HOOD_MIN_FLOW).
   * AL_HOOD_AIRFLOW: blower running > HOOD_START_DELAY and airflow too low for
     HOOD_FAIL_DELAY -> fryer shut off (latched).
   * AL_HOOD_FILTER: HEPA dP > HOOD_DP_ON for HOOD_DP_DELAY (warning, self-resetting).
   * AL_INTERLOCK: hood filters not in place (follows the input).
   * AL_FIRE: fire suppression discharged (latched while the input is on).
   * AL_PUMP_OVL (E-03): pump current > PUMP_OVL_A for PUMP_OVL_DELAY (latched).
   Common trip (bTrip) = fire OR hood airflow OR interlock OR HMI comm lost.
   ============================================================================= *)
PROGRAM P320_Safety

IF bFireDischarged THEN
    bAlFire := TRUE;
END_IF;

(* Hood blower and airflow *)
bHoodFan := bEnableCmd AND NOT bAlFire;
IF bHoodFan THEN
    tHoodRun := tHoodRun + T_CYCLE;
ELSE
    tHoodRun := 0.0;
END_IF;
IF bHoodFan AND tHoodRun >= HOOD_START_DELAY AND rHoodAirflow < HOOD_MIN_FLOW THEN
    tHoodFail := tHoodFail + T_CYCLE;
ELSE
    tHoodFail := 0.0;
END_IF;
IF tHoodFail >= HOOD_FAIL_DELAY THEN
    bAlHoodAirflow := TRUE;
END_IF;

(* HEPA filter loading *)
IF rHoodDp > HOOD_DP_ON THEN
    tHoodDp := tHoodDp + T_CYCLE;
ELSE
    tHoodDp := 0.0;
END_IF;
IF tHoodDp >= HOOD_DP_DELAY THEN
    bAlHoodFilter := TRUE;
ELSIF rHoodDp < HOOD_DP_OFF THEN
    bAlHoodFilter := FALSE;
END_IF;

bAlInterlock := NOT bFiltersIn;

(* Filter pump overload (bPumpRun is the output of the previous cycle) *)
IF bPumpRun AND rPumpCurrent > PUMP_OVL_A THEN
    tPumpOvl := tPumpOvl + T_CYCLE;
ELSE
    tPumpOvl := 0.0;
END_IF;
IF tPumpOvl >= PUMP_OVL_DELAY THEN
    bAlPumpOvl := TRUE;
END_IF;

(* Alarm reset (pulse from the HMI). P400 writes the register back to 0. *)
IF bResetCmd THEN
    IF NOT bFireDischarged THEN
        bAlFire := FALSE;
    END_IF;
    bAlHoodAirflow := FALSE;
    bAlPumpOvl := FALSE;
    tHoodFail := 0.0;
    tPumpOvl := 0.0;
END_IF;

bTrip   := bAlFire OR bAlHoodAirflow OR bAlInterlock OR bCommLost;
bEnable := bEnableCmd AND NOT bTrip;
bHeatOk := bHoodFan AND rHoodAirflow >= HOOD_MIN_FLOW;

END_PROGRAM
