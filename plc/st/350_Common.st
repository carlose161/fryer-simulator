(* =============================================================================
   P350_Common  -  Filter pump, buzzer, fryer state and alarm word
   -----------------------------------------------------------------------------
   ALARM_WORD bits:
     0 AL_HI_LIMIT_L   1 AL_HI_LIMIT_R   2 AL_LOW_OIL_L    3 AL_LOW_OIL_R
     4 AL_PROBE_L      5 AL_PROBE_R      6 AL_NO_HEAT_L    7 AL_NO_HEAT_R
     8 AL_LIFT_L       9 AL_LIFT_R      10 AL_PUMP_OVL    11 AL_HOOD_FILTER
    12 AL_HOOD_AIRFLOW 13 AL_INTERLOCK   14 AL_FIRE        15 HMI comm lost (extra)
   ============================================================================= *)
PROGRAM P350_Common

bPumpRun := (bPumpReqL OR bPumpReqR) AND NOT bAlPumpOvl;
bBuzzer  := bBuzzL OR bBuzzR OR bTrip;

IF bTrip OR iStateL = 9 OR iStateR = 9 THEN
    iUnitState := 2;                                    (* Fault *)
ELSIF bEnableCmd THEN
    iUnitState := 1;                                    (* On *)
ELSE
    iUnitState := 0;                                    (* Off *)
END_IF;

wAlarmWord := 16#0000;
IF bAlHiLimitL    THEN wAlarmWord := wAlarmWord OR 16#0001; END_IF;
IF bAlHiLimitR    THEN wAlarmWord := wAlarmWord OR 16#0002; END_IF;
IF bAlLowOilL     THEN wAlarmWord := wAlarmWord OR 16#0004; END_IF;
IF bAlLowOilR     THEN wAlarmWord := wAlarmWord OR 16#0008; END_IF;
IF bAlProbeL      THEN wAlarmWord := wAlarmWord OR 16#0010; END_IF;
IF bAlProbeR      THEN wAlarmWord := wAlarmWord OR 16#0020; END_IF;
IF bAlNoHeatL     THEN wAlarmWord := wAlarmWord OR 16#0040; END_IF;
IF bAlNoHeatR     THEN wAlarmWord := wAlarmWord OR 16#0080; END_IF;
IF bAlLiftL       THEN wAlarmWord := wAlarmWord OR 16#0100; END_IF;
IF bAlLiftR       THEN wAlarmWord := wAlarmWord OR 16#0200; END_IF;
IF bAlPumpOvl     THEN wAlarmWord := wAlarmWord OR 16#0400; END_IF;
IF bAlHoodFilter  THEN wAlarmWord := wAlarmWord OR 16#0800; END_IF;
IF bAlHoodAirflow THEN wAlarmWord := wAlarmWord OR 16#1000; END_IF;
IF bAlInterlock   THEN wAlarmWord := wAlarmWord OR 16#2000; END_IF;
IF bAlFire        THEN wAlarmWord := wAlarmWord OR 16#4000; END_IF;
IF bCommLost      THEN wAlarmWord := wAlarmWord OR 16#8000; END_IF;

END_PROGRAM
