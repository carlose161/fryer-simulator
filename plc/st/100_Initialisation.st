(* =============================================================================
   P100_Initialisation  -  Variable initialisation
   -----------------------------------------------------------------------------
   Called by P000_Main on the first cycle (bInitDone = FALSE).
   Clears the common states, alarms and timers (each FB_Vat starts in Off by
   itself). If the setpoint registers were never written (PLC just started),
   loads the default setpoints so the simulator / HMI can see them.
   ============================================================================= *)
PROGRAM P100_Initialisation

iUnitState := 0;  iStateL := 0;  iStateR := 0;
bPumpRun := FALSE;  bHoodFan := FALSE;  bBuzzer := FALSE;
bAlPumpOvl := FALSE;  bAlHoodFilter := FALSE;  bAlHoodAirflow := FALSE;
bAlInterlock := FALSE;  bAlFire := FALSE;  bCommLost := FALSE;
tHb := 0.0;  tComm := 0.0;  tHoodRun := 0.0;  tHoodFail := 0.0;  tHoodDp := 0.0;  tPumpOvl := 0.0;
uPlcHb := 0;  uLastHmiHb := HMI_HEARTBEAT;

(* Default setpoints if the registers were never written *)
IF SP_COOK_T_L = 0 AND SP_COOK_T_R = 0 AND SP_IDLE_T = 0 THEN
    SP_COOK_T_L       := REAL_TO_INT(DEF_SP_COOK_T * 10.0);
    SP_COOK_T_R       := REAL_TO_INT(DEF_SP_COOK_T * 10.0);
    SP_COOK_TIME_L    := REAL_TO_UINT(DEF_SP_COOK_TIME_L);
    SP_COOK_TIME_R    := REAL_TO_UINT(DEF_SP_COOK_TIME_R);
    SP_IDLE_T         := REAL_TO_INT(DEF_SP_IDLE_T * 10.0);
    SP_IDLE_DELAY     := REAL_TO_UINT(DEF_SP_IDLE_DELAY);
    SP_FILTER_BATCHES := REAL_TO_UINT(DEF_SP_FILTER_BATCHES);
    SP_FILTER_TIME    := REAL_TO_UINT(DEF_SP_FILTER_TIME);
END_IF;

(* Pulses left over from before the restart are ignored *)
CMD_COOK_L := FALSE;   CMD_COOK_R := FALSE;
CMD_CANCEL_L := FALSE; CMD_CANCEL_R := FALSE;
CMD_FILTER_L := FALSE; CMD_FILTER_R := FALSE;
CMD_IDLE := FALSE;     CMD_ALARM_RESET := FALSE;
bInitDone := TRUE;

END_PROGRAM
