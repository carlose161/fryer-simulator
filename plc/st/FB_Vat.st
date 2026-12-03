(* =============================================================================
   FB_Vat  -  One fryer vat: sequence, heater PI, auto-lift, cook timer,
              filtering steps and vat alarms
   -----------------------------------------------------------------------------
   One instance per vat (P330 left, P340 right). Same logic as VatControl in
   fryersim/models/fryer.py, so the virtual PLC and the M172 behave the same.

   States (iState):
     0 Off        fryer OFF (or common trip)
     1 Heating    heating to the cook setpoint; a COOK pressed now is kept
                  pending and starts as soon as the oil is ready
     2 Ready      at temperature, waiting for COOK
     3 Cooking    basket down; the countdown runs while the basket is in the oil
     4 Done       basket up, buzzer for DONE_TIME, batch counter + 1
     5 Idle       energy saving at the idle setpoint (CMD_IDLE or auto idle)
     6 Draining   heaters off, operator opens the drain valve
     7 Filtering  pump circulates the oil through the filter pan
     8 Refilling  operator closes the drain, pump refills the vat
     9 Fault      hi-limit, probe, no-heat or lift alarm: heater off, basket up
   Forced filtering: once iBatches >= rFilterBatches a new cook is refused.
   ============================================================================= *)
FUNCTION_BLOCK FB_Vat
VAR_INPUT
    rDt            : REAL := 0.1;   (* cycle time [s] *)
    rT             : REAL;          (* oil temperature [degC] *)
    rLvl           : REAL;          (* oil level [%] *)
    rPos           : REAL;          (* basket position [%] 0 up, 100 down *)
    bDrainOpen     : BOOL;
    bHlTrip        : BOOL;          (* hi-limit thermostat tripped (hardware) *)
    bEnable        : BOOL;          (* fryer ON and no common trip *)
    bHeatOk        : BOOL;          (* hood airflow proven *)
    bCook          : BOOL;          (* pulses *)
    bCancel        : BOOL;
    bFilter        : BOOL;
    bIdle          : BOOL;
    bReset         : BOOL;
    rSpCook        : REAL;          (* degC *)
    rSpTime        : REAL;          (* s *)
    rSpIdle        : REAL;          (* degC *)
    rIdleDelay     : REAL;          (* min *)
    rFilterBatches : REAL;
    rFilterTime    : REAL;          (* s *)
    bPumpFree      : BOOL;          (* the other vat is not using the filter pump *)
END_VAR
VAR_OUTPUT
    iState         : INT;
    rHeat          : REAL;          (* heater output [%] *)
    bLift          : BOOL;          (* TRUE = basket down *)
    bRetValve      : BOOL;          (* oil return valve to this vat *)
    bPumpReq       : BOOL;          (* this vat needs the filter pump *)
    rRemainOut     : REAL;          (* s shown on the HMI *)
    iBatches       : INT;           (* batches since the last filtering *)
    bBuzzer        : BOOL;
    bAlHiLimit     : BOOL;          (* E-04, latched *)
    bAlLowOil      : BOOL;          (* self-resetting with hysteresis *)
    bAlProbe       : BOOL;          (* E-09, latched *)
    bAlNoHeat      : BOOL;          (* E-10, latched *)
    bAlLift        : BOOL;          (* E-01, latched *)
END_VAR
VAR
    fbPi           : FB_PI;
    iPrev          : INT;
    tState         : REAL;
    rRemain        : REAL;
    bPend          : BOOL;          (* cook pending while heating *)
    bCooked        : BOOL;          (* one cook done since power-up (needed for auto idle) *)
    tIdle          : REAL;
    tLow           : REAL;
    tNoHeat        : REAL;
    rTStart        : REAL;
    tLift          : REAL;
    bFault         : BOOL;
    bFilterDue     : BOOL;
    bAllowed       : BOOL;
    bPiReset       : BOOL := TRUE;
    rSp            : REAL;
END_VAR

(* ================= Alarms ================= *)
IF bHlTrip THEN
    bAlHiLimit := TRUE;
END_IF;
IF rT < PROBE_MIN OR rT > PROBE_MAX THEN
    bAlProbe := TRUE;
END_IF;

(* Low oil level: not while the vat is being drained / filtered / refilled *)
IF (iState < 6 OR iState > 8) AND rLvl < LOW_OIL_ON THEN
    tLow := tLow + rDt;
ELSE
    tLow := 0.0;
END_IF;
IF tLow >= LOW_OIL_DELAY THEN
    bAlLowOil := TRUE;
ELSIF rLvl > LOW_OIL_OFF THEN
    bAlLowOil := FALSE;
END_IF;

(* No heat (E-10): full heat for NOHEAT_TIME and the oil rose less than NOHEAT_RISE *)
IF (iState = 1 OR iState = 5) AND rHeat >= NOHEAT_OUT THEN
    IF tNoHeat = 0.0 THEN
        rTStart := rT;
    END_IF;
    tNoHeat := tNoHeat + rDt;
    IF tNoHeat >= NOHEAT_TIME THEN
        IF rT - rTStart < NOHEAT_RISE THEN
            bAlNoHeat := TRUE;
        END_IF;
        tNoHeat := 0.0;
    END_IF;
ELSE
    tNoHeat := 0.0;
END_IF;

(* Auto-lift (E-01): the basket must reach the commanded position in LIFT_TIMEOUT *)
IF (iState = 3 AND rPos < LIFT_DOWN_POS) OR (iState <> 3 AND rPos > LIFT_UP_POS) THEN
    tLift := tLift + rDt;
ELSE
    tLift := 0.0;
END_IF;
IF tLift >= LIFT_TIMEOUT THEN
    bAlLift := TRUE;
END_IF;

(* Reset: the hi-limit alarm stays until the thermostat itself is reset *)
IF bReset THEN
    IF NOT bHlTrip THEN
        bAlHiLimit := FALSE;
    END_IF;
    bAlProbe := FALSE;  bAlNoHeat := FALSE;  bAlLift := FALSE;
    tNoHeat := 0.0;     tLift := 0.0;
    IF iState = 9 THEN
        iState := 0;
    END_IF;
END_IF;

bFault := bAlHiLimit OR bAlProbe OR bAlNoHeat OR bAlLift;
bFilterDue := INT_TO_REAL(iBatches) >= rFilterBatches;

(* ================= Sequence ================= *)
tState := tState + rDt;
iPrev := iState;

IF bFault THEN
    iState := 9;
ELSIF NOT bEnable THEN
    IF iState <> 9 THEN
        iState := 0;
    END_IF;
ELSIF iState = 0 THEN
    iState := 1;
ELSIF iState = 1 THEN                                   (* Heating *)
    IF bCook AND NOT bFilterDue THEN
        bPend := TRUE;
    END_IF;
    IF bFilter AND bPumpFree THEN
        iState := 6;
    ELSIF rT >= rSpCook - READY_BAND THEN
        IF bPend AND NOT bAlLowOil THEN
            iState := 3;
        ELSE
            iState := 2;
        END_IF;
    END_IF;
ELSIF iState = 2 THEN                                   (* Ready *)
    tIdle := tIdle + rDt;
    IF bFilter AND bPumpFree THEN
        iState := 6;
    ELSIF bCook AND NOT bFilterDue AND NOT bAlLowOil THEN
        iState := 3;
    ELSIF bIdle OR (bCooked AND tIdle >= rIdleDelay * 60.0) THEN
        iState := 5;
    ELSIF rT < rSpCook - REHEAT_BAND THEN
        iState := 1;
    END_IF;
ELSIF iState = 3 THEN                                   (* Cooking *)
    IF rPos >= LIFT_DOWN_POS THEN
        rRemain := MAX(0.0, rRemain - rDt);
    END_IF;
    IF bCancel THEN
        iState := 2;
    ELSIF rRemain <= 0.0 THEN
        iState := 4;
    END_IF;
ELSIF iState = 4 THEN                                   (* Done *)
    IF tState >= DONE_TIME THEN
        iState := 2;
    END_IF;
ELSIF iState = 5 THEN                                   (* Idle *)
    IF bFilter AND bPumpFree THEN
        iState := 6;
    ELSIF bCook AND NOT bFilterDue THEN
        bPend := TRUE;
        iState := 1;
    ELSIF bIdle THEN
        iState := 1;
    END_IF;
ELSIF iState = 6 THEN                                   (* Draining *)
    IF bCancel THEN
        iState := 8;
    ELSIF bDrainOpen AND rLvl < DRAINED_LVL THEN
        iState := 7;
    END_IF;
ELSIF iState = 7 THEN                                   (* Filtering *)
    IF bCancel OR tState >= rFilterTime THEN
        iState := 8;
    END_IF;
ELSIF iState = 8 THEN                                   (* Refilling *)
    IF NOT bDrainOpen AND (rLvl >= REFILL_LVL OR tState >= REFILL_TIMEOUT) THEN
        iBatches := 0;
        iState := 1;
    END_IF;
END_IF;

(* Entry actions *)
IF iState <> iPrev THEN
    tState := 0.0;
    IF iState = 3 THEN
        rRemain := rSpTime;
        bPend := FALSE;
        tIdle := 0.0;
    ELSIF iState = 4 THEN
        IF iBatches < 32767 THEN
            iBatches := iBatches + 1;
        END_IF;
        bCooked := TRUE;
    ELSIF iState = 2 THEN
        tIdle := 0.0;
    ELSIF iState = 0 OR iState = 6 OR iState = 9 THEN
        bPend := FALSE;
    END_IF;
END_IF;

(* ================= Heater: PI on the oil temperature ================= *)
IF iState = 5 THEN
    rSp := rSpIdle;
ELSE
    rSp := rSpCook;
END_IF;
bAllowed := iState >= 1 AND iState <= 5 AND bHeatOk AND NOT bAlLowOil AND NOT bAlHiLimit;
IF bAllowed THEN
    fbPi(rError := rSp - rT, rDt := rDt, rKp := HEAT_KP, rTi := HEAT_TI,
         rLo := 0.0, rHi := 100.0, bReset := bPiReset, rResetVal := 0.0);
    bPiReset := FALSE;
    rHeat := fbPi.rOut;
ELSE
    rHeat := 0.0;
    bPiReset := TRUE;
END_IF;

(* ================= Outputs ================= *)
bLift     := iState = 3;
bRetValve := iState = 7 OR iState = 8;
bPumpReq  := bRetValve;
bBuzzer   := iState = 4 OR iState = 9;
IF iState = 3 THEN
    rRemainOut := rRemain;
ELSIF iState = 1 OR iState = 2 OR iState = 5 THEN
    rRemainOut := rSpTime;
ELSE
    rRemainOut := 0.0;
END_IF;

END_FUNCTION_BLOCK
