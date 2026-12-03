(* =============================================================================
   P330_Vat_Left  -  Left vat
   -----------------------------------------------------------------------------
   One FB_Vat instance. The filter pump is shared: this vat may only start a
   filtering when the other vat is not draining / filtering / refilling.
   (P330 runs before P340, so when both FILTER buttons arrive in the same
   cycle the left vat gets the pump.)
   ============================================================================= *)
PROGRAM P330_Vat_Left
VAR
    fbVat : FB_Vat;
END_VAR

fbVat(rDt := T_CYCLE, rT := rOilTL, rLvl := rLvlL, rPos := rPosL,
      bDrainOpen := bDrainL, bHlTrip := bHlTripL, bEnable := bEnable, bHeatOk := bHeatOk,
      bCook := bCookL, bCancel := bCancelL, bFilter := bFilterL, bIdle := bIdleCmd, bReset := bResetCmd,
      rSpCook := rSpCookTL, rSpTime := rSpCookTimeL, rSpIdle := rSpIdleT, rIdleDelay := rSpIdleDelay,
      rFilterBatches := rSpFilterBatches, rFilterTime := rSpFilterTime,
      bPumpFree := iStateR < 6 OR iStateR > 8);

iStateL     := fbVat.iState;
rHeatL      := fbVat.rHeat;
rRemainL    := fbVat.rRemainOut;
iBatchesL   := fbVat.iBatches;
bLiftL      := fbVat.bLift;
bRetL       := fbVat.bRetValve;
bPumpReqL   := fbVat.bPumpReq;
bBuzzL      := fbVat.bBuzzer;
bAlHiLimitL := fbVat.bAlHiLimit;
bAlLowOilL  := fbVat.bAlLowOil;
bAlProbeL   := fbVat.bAlProbe;
bAlNoHeatL  := fbVat.bAlNoHeat;
bAlLiftL    := fbVat.bAlLift;

END_PROGRAM
