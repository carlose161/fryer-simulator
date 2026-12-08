(* =============================================================================
   FB_PI  -  Simple PI controller with anti-windup
   Standard IEC 61131-3, no libraries. Same formula as the PI class of the
   Python simulator (fryersim/models/fryer.py), so both behave the same way.

       P   = Kp * e
       I   = LIMIT(Lo - P,  I + Kp * e * dt / Ti,  Hi - P)    (anti-windup)
       I   = LIMIT(Lo, I, Hi)          (the integral alone also stays in the output range,
                                        so a long saturation cannot wind it far negative)
       OUT = LIMIT(Lo,  P + I,  Hi)

   Usage:
       fbPi(rError := SP - PV, rDt := T_CYCLE, rKp := 0.05, rTi := 20.0,
            rLo := 30.0, rHi := 100.0, bReset := FALSE, rResetVal := 0.0);
       output := fbPi.rOut;

   bReset = TRUE loads the integral with rResetVal before computing
   (bumpless start from a known value, same as PI.reset() in Python).
   ============================================================================= *)
FUNCTION_BLOCK FB_PI
VAR_INPUT
    rError    : REAL;          (* error = setpoint - measurement (reversed for cooling) *)
    rDt       : REAL := 0.1;   (* cycle time [s] *)
    rKp       : REAL := 1.0;   (* proportional gain *)
    rTi       : REAL := 60.0;  (* integral time [s] *)
    rLo       : REAL := 0.0;   (* minimum output *)
    rHi       : REAL := 100.0; (* maximum output *)
    bReset    : BOOL;          (* TRUE: integral := rResetVal *)
    rResetVal : REAL;
END_VAR
VAR_OUTPUT
    rOut      : REAL;
END_VAR
VAR
    rP        : REAL;
    rI        : REAL;
END_VAR

IF bReset THEN
    rI := rResetVal;
END_IF;

rP := rKp * rError;

IF rTi > 0.0 THEN
    rI := LIMIT(rLo - rP, rI + rKp * rError * rDt / rTi, rHi - rP);
END_IF;
rI := LIMIT(rLo, rI, rHi);

rOut := LIMIT(rLo, rP + rI, rHi);

END_FUNCTION_BLOCK
