(* =============================================================================
   P000_Main  -  Automatic fryer (2 vats, auto-lift, filtration, ventless hood)
   -----------------------------------------------------------------------------
   Schneider M172  -  EcoStruxure Machine Expert - HVAC  -  Structured Text
   The Python simulator ("Real PLC + simulated process (HIL)" mode) plays the
   fryer: it reads the outputs of this program and writes the measurements.
   The PLC does ONLY control + Modbus exchange.

   This is the ONLY program assigned to the cyclic (Timed) task, period
   100 ms (= T_CYCLE in GVL_Fryer). It calls the others in order:
     P100_Initialisation   variable initialisation (first cycle only)
     P200_Read_Inputs      Modbus (or physical) inputs -> internal variables
     P300_Fryer_Control    fryer control (calls P310..P350)
     P400_Write_Outputs    internal variables -> Modbus (or physical) outputs
   ============================================================================= *)
PROGRAM P000_Main

(* 100 - Initialisation: only on the first cycle after the PLC starts *)
IF NOT bInitDone THEN
    P100_Initialisation();
END_IF;

(* 200 - Read inputs *)
P200_Read_Inputs();

(* 300 - Fryer control *)
P300_Fryer_Control();

(* 400 - Write outputs *)
P400_Write_Outputs();

END_PROGRAM
