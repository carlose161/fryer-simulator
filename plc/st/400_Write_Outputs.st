(* =============================================================================
   P400_Write_Outputs  -  Write internal variables to the outputs
   -----------------------------------------------------------------------------
   Engineering units -> scaled Modbus registers (45.2 % -> 452), states and
   alarms, and the pulse commands back to 0 once they have been handled.
   ============================================================================= *)
PROGRAM P400_Write_Outputs

(* ---------- Analog outputs and states ---------- *)
VAT_STATE_L   := INT_TO_UINT(iStateL);
VAT_STATE_R   := INT_TO_UINT(iStateR);
HEAT_OUT_L    := REAL_TO_UINT(LIMIT(0.0, rHeatL, 100.0) * 10.0);
HEAT_OUT_R    := REAL_TO_UINT(LIMIT(0.0, rHeatR, 100.0) * 10.0);
COOK_REMAIN_L := REAL_TO_UINT(LIMIT(0.0, rRemainL + 0.499, 1800.0));   (* rounded up: 179.3 s -> 180 *)
COOK_REMAIN_R := REAL_TO_UINT(LIMIT(0.0, rRemainR + 0.499, 1800.0));
BATCH_CNT_L   := INT_TO_UINT(iBatchesL);
BATCH_CNT_R   := INT_TO_UINT(iBatchesR);
UNIT_STATE    := INT_TO_UINT(iUnitState);
ALARM_WORD    := wAlarmWord;
PLC_HEARTBEAT := uPlcHb;

(* ---------- Digital outputs ---------- *)
LIFT_DOWN_L := bLiftL;
LIFT_DOWN_R := bLiftR;
RET_VALVE_L := bRetL;
RET_VALVE_R := bRetR;
PUMP_RUN    := bPumpRun;
HOOD_FAN    := bHoodFan;
BUZZER      := bBuzzer;

(* ---------- Alarms ---------- *)
AL_HI_LIMIT_L   := bAlHiLimitL;
AL_HI_LIMIT_R   := bAlHiLimitR;
AL_LOW_OIL_L    := bAlLowOilL;
AL_LOW_OIL_R    := bAlLowOilR;
AL_PROBE_L      := bAlProbeL;
AL_PROBE_R      := bAlProbeR;
AL_NO_HEAT_L    := bAlNoHeatL;
AL_NO_HEAT_R    := bAlNoHeatR;
AL_LIFT_L       := bAlLiftL;
AL_LIFT_R       := bAlLiftR;
AL_PUMP_OVL     := bAlPumpOvl;
AL_HOOD_FILTER  := bAlHoodFilter;
AL_HOOD_AIRFLOW := bAlHoodAirflow;
AL_INTERLOCK    := bAlInterlock;
AL_FIRE         := bAlFire;

(* ---------- Pulses: the PLC writes the command back to 0 once handled ---------- *)
IF bCookL   THEN CMD_COOK_L := FALSE;      END_IF;
IF bCookR   THEN CMD_COOK_R := FALSE;      END_IF;
IF bCancelL THEN CMD_CANCEL_L := FALSE;    END_IF;
IF bCancelR THEN CMD_CANCEL_R := FALSE;    END_IF;
IF bFilterL THEN CMD_FILTER_L := FALSE;    END_IF;
IF bFilterR THEN CMD_FILTER_R := FALSE;    END_IF;
IF bIdleCmd THEN CMD_IDLE := FALSE;        END_IF;
IF bResetCmd THEN CMD_ALARM_RESET := FALSE; END_IF;

(* ===== REAL FRYER (bUseModbusInputs = FALSE) =====
   Add here, inside  IF NOT bUseModbusInputs THEN ... END_IF; :
   1) Publish the measurements so the HMI can see them:
        OIL_T_L := REAL_TO_INT(rOilTL * 10.0);   OIL_LVL_L := REAL_TO_UINT(rLvlL * 10.0);  ...
   2) Drive the physical outputs of the M172, e.g.:
        DO_HEAT_L := time-proportioned rHeatL (contactor, e.g. 10 s period);
        DO_LIFT_DOWN_L := bLiftL;   DO_PUMP := bPumpRun;   DO_HOOD_FAN := bHoodFan;
        DO_RET_VALVE_L := bRetL;    DO_BUZZER := bBuzzer;
      (the DO_ names depend on the I/O configuration of your M172) *)

END_PROGRAM
