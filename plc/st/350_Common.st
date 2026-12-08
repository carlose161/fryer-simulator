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

(* Fryer state = the most "active" state of the two vats, for the HMI / dashboard:
   0 Off  1 Heating  2 Ready  3 Cooking  4 Filtering  5 Idle  9 Fault *)
IF bTrip OR iStateL = 9 OR iStateR = 9 THEN
    iUnitState := 9;                                    (* Fault *)
ELSIF NOT bEnableCmd THEN
    iUnitState := 0;                                    (* Off *)
ELSIF iStateL = 3 OR iStateL = 4 OR iStateR = 3 OR iStateR = 4 THEN
    iUnitState := 3;                                    (* Cooking (or basket just done) *)
ELSIF iStateL >= 6 OR iStateR >= 6 THEN
    iUnitState := 4;                                    (* Filtering: draining, filtering, refilling *)
ELSIF iStateL <= 1 OR iStateR <= 1 THEN
    iUnitState := 1;                                    (* Heating (also while the hood starts) *)
ELSIF iStateL = 2 OR iStateR = 2 THEN
    iUnitState := 2;                                    (* Ready *)
ELSE
    iUnitState := 5;                                    (* Idle: both vats in idle *)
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
