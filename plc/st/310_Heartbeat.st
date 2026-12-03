(* =============================================================================
   P310_Heartbeat  -  PLC heartbeat
   -----------------------------------------------------------------------------
   uPlcHb +1 every second (written to PLC_HEARTBEAT by P400). The simulator
   uses it to check that the PLC program is running.
   ============================================================================= *)
PROGRAM P310_Heartbeat

tHb := tHb + T_CYCLE;
IF tHb >= 1.0 - 0.5 * T_CYCLE THEN       (* margin for REAL rounding *)
    tHb := 0.0;
    IF uPlcHb >= 65535 THEN
        uPlcHb := 0;
    ELSE
        uPlcHb := uPlcHb + 1;
    END_IF;
END_IF;

END_PROGRAM
