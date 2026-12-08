(* =============================================================================
   GVL_Fryer  -  Internal variables and tuning constants of the fryer program
   -----------------------------------------------------------------------------
   The control programs (P3xx, FB_Vat) only work on these variables, in
   engineering units (degC, %, s, A). P200 fills them from the Modbus
   registers and P400 copies them back, so the control does not change when
   the machine moves from Modbus (simulator, HIL) to physical I/O.
   The constants are the same values as fryersim/models/fryer.py.
   ============================================================================= *)
VAR_GLOBAL
    bInitDone        : BOOL;
    bUseModbusInputs : BOOL := TRUE;    (* TRUE: measurements come from the simulator (HIL) *)
    bCommWatchdogEn  : BOOL := TRUE;    (* FALSE: no trip when the HMI heartbeat stops *)

    (* ---- Measurements in engineering units ---- *)
    rOilTL, rOilTR       : REAL;        (* degC *)
    rLvlL, rLvlR         : REAL;        (* % of the fill line *)
    rPosL, rPosR         : REAL;        (* basket position, 0 up / 100 in oil *)
    rPanLvl              : REAL;        (* % of one vat *)
    rPumpCurrent         : REAL;        (* A *)
    rHoodAirflow         : REAL;        (* m3/h *)
    rHoodDp              : REAL;        (* Pa *)
    bDrainL, bDrainR     : BOOL;
    bHlTripL, bHlTripR   : BOOL;
    bFiltersIn           : BOOL;
    bFireDischarged      : BOOL;

    (* ---- Setpoints ---- *)
    rSpCookTL, rSpCookTR       : REAL;  (* degC *)
    rSpCookTimeL, rSpCookTimeR : REAL;  (* s *)
    rSpIdleT                   : REAL;  (* degC *)
    rSpIdleDelay               : REAL;  (* min *)
    rSpFilterBatches           : REAL;
    rSpFilterTime              : REAL;  (* s *)

    (* ---- Commands (pulses) ---- *)
    bEnableCmd                 : BOOL;
    bCookL, bCookR             : BOOL;
    bCancelL, bCancelR         : BOOL;
    bFilterL, bFilterR         : BOOL;
    bIdleCmd                   : BOOL;
    bResetCmd                  : BOOL;

    (* ---- Results of the control ---- *)
    iStateL, iStateR           : INT;   (* 0 Off 1 Heating 2 Ready 3 Cooking 4 Done 5 Idle 6 Draining 7 Filtering 8 Refilling 9 Fault *)
    rHeatL, rHeatR             : REAL;  (* heater output % *)
    rRemainL, rRemainR         : REAL;  (* s *)
    iBatchesL, iBatchesR       : INT;
    bLiftL, bLiftR             : BOOL;
    bRetL, bRetR               : BOOL;
    bPumpReqL, bPumpReqR       : BOOL;
    bBuzzL, bBuzzR             : BOOL;
    bPumpRun, bHoodFan, bBuzzer : BOOL;
    iUnitState                 : INT;   (* 0 Off 1 Heating 2 Ready 3 Cooking 4 Filtering 5 Idle 9 Fault *)
    bEnable, bHeatOk, bTrip    : BOOL;
    wAlarmWord                 : WORD;
    uPlcHb, uLastHmiHb         : UINT;

    (* ---- Alarms ---- *)
    bAlHiLimitL, bAlHiLimitR   : BOOL;
    bAlLowOilL, bAlLowOilR     : BOOL;
    bAlProbeL, bAlProbeR       : BOOL;
    bAlNoHeatL, bAlNoHeatR     : BOOL;
    bAlLiftL, bAlLiftR         : BOOL;
    bAlPumpOvl, bAlHoodFilter, bAlHoodAirflow, bAlInterlock, bAlFire, bCommLost : BOOL;

    (* ---- Timers (second counters, + T_CYCLE per scan) ---- *)
    tHb, tComm, tHoodRun, tHoodFail, tHoodDp, tPumpOvl : REAL;
END_VAR

VAR_GLOBAL CONSTANT
    T_CYCLE          : REAL := 0.1;     (* cyclic task period [s] *)
    COMM_TIMEOUT     : REAL := 10.0;    (* s without HMI heartbeat = communication lost *)

    (* Default setpoints (written by P100 when the registers are 0) *)
    DEF_SP_COOK_T    : REAL := 177.0;   (* degC (350 degF) *)
    DEF_SP_COOK_TIME_L : REAL := 180.0; (* s *)
    DEF_SP_COOK_TIME_R : REAL := 210.0; (* s *)
    DEF_SP_IDLE_T    : REAL := 121.0;   (* degC (250 degF) *)
    DEF_SP_IDLE_DELAY : REAL := 10.0;   (* min *)
    DEF_SP_FILTER_BATCHES : REAL := 8.0;
    DEF_SP_FILTER_TIME : REAL := 120.0; (* s *)

    (* Heater PI *)
    HEAT_KP          : REAL := 8.0;     (* % per degC *)
    HEAT_TI          : REAL := 120.0;   (* s *)

    (* Vat sequence *)
    READY_BAND       : REAL := 2.0;     (* Heating -> Ready when T >= SP - 2 *)
    REHEAT_BAND      : REAL := 15.0;    (* Ready -> Heating when T < SP - 15 *)
    DONE_TIME        : REAL := 5.0;     (* s with the buzzer at the end of a cook *)
    LIFT_DOWN_POS    : REAL := 90.0;    (* basket considered down [%] *)
    LIFT_UP_POS      : REAL := 10.0;    (* basket considered up [%] *)
    LIFT_TIMEOUT     : REAL := 10.0;    (* s to reach the position, else E-01 *)
    DRAINED_LVL      : REAL := 5.0;     (* % : vat empty, filtering starts *)
    REFILL_LVL       : REAL := 97.0;    (* % : vat full again *)
    REFILL_TIMEOUT   : REAL := 120.0;   (* s : end the refill even if the level is not reached *)

    (* Vat alarms *)
    LOW_OIL_ON       : REAL := 80.0;    (* % *)
    LOW_OIL_OFF      : REAL := 85.0;    (* % *)
    LOW_OIL_DELAY    : REAL := 3.0;     (* s *)
    PROBE_MIN        : REAL := -20.0;   (* degC, below = probe error E-09 *)
    PROBE_MAX        : REAL := 260.0;   (* degC, above = probe error E-09 *)
    NOHEAT_OUT       : REAL := 90.0;    (* % heater output considered "full heat" *)
    NOHEAT_TIME      : REAL := 180.0;   (* s window *)
    NOHEAT_RISE      : REAL := 5.0;     (* degC minimum rise in the window, else E-10 *)

    (* Common alarms *)
    PUMP_OVL_A       : REAL := 6.0;     (* A, pump overload E-03 *)
    PUMP_OVL_DELAY   : REAL := 15.0;    (* s *)
    HOOD_MIN_FLOW    : REAL := 500.0;   (* m3/h, airflow proven / too low *)
    HOOD_START_DELAY : REAL := 15.0;    (* s after the blower starts *)
    HOOD_FAIL_DELAY  : REAL := 10.0;    (* s *)
    HOOD_DP_ON       : REAL := 450.0;   (* Pa, HEPA filter to replace *)
    HOOD_DP_OFF      : REAL := 400.0;   (* Pa *)
    HOOD_DP_DELAY    : REAL := 5.0;     (* s *)
END_VAR
