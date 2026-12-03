(* =============================================================================
   P300_Fryer_Control  -  Fryer control
   -----------------------------------------------------------------------------
   Calls the control programs in order. Each one works only on the internal
   variables of GVL_Fryer (engineering units).
   ============================================================================= *)
PROGRAM P300_Fryer_Control

P310_Heartbeat();       (* PLC_HEARTBEAT +1 every second *)
P320_Safety();          (* hood, fire suppression, interlock, pump overload, common trip *)
P330_Vat_Left();        (* left vat: FB_Vat instance *)
P340_Vat_Right();       (* right vat: FB_Vat instance *)
P350_Common();          (* filter pump, hood blower, buzzer, fryer state, alarm word *)

END_PROGRAM
