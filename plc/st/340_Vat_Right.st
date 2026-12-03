(* =============================================================================
   P340_Vat_Right  -  Right vat
   -----------------------------------------------------------------------------
   One FB_Vat instance. The filter pump is shared: this vat may only start a
   filtering when the other vat is not draining / filtering / refilling.
   (P330 runs before P340, so when both FILTER buttons arrive in the same
   cycle the left vat gets the pump.)
   ============================================================================= *)
PROGRAM P340_Vat_Right
VAR
    fbVat : FB_Vat;
END_VAR

fbVat(rDt := T_CYCLE, rT := rOilTR, rLvl := rLvlR, rPos := rPosR,
      bDrainOpen := bDrainR, bHlTrip := bHlTripR, bEnable := bEnable, bHeatOk := bHeatOk,
      bCook := bCookR, bCancel := bCancelR, bFilter := bFilterR, bIdle := bIdleCmd, bReset := bResetCmd,
      rSpCook := rSpCookTR, rSpTime := rSpCookTimeR, rSpIdle := rSpIdleT, rIdleDelay := rSpIdleDelay,
      rFilterBatches := rSpFilterBatches, rFilterTime := rSpFilterTime,
      bPumpFree := iStateL < 6 OR iStateL > 8);

iStateR     := fbVat.iState;
rHeatR      := fbVat.rHeat;
rRemainR    := fbVat.rRemainOut;
iBatchesR   := fbVat.iBatches;
bLiftR      := fbVat.bLift;
bRetR       := fbVat.bRetValve;
bPumpReqR   := fbVat.bPumpReq;
bBuzzR      := fbVat.bBuzzer;
bAlHiLimitR := fbVat.bAlHiLimit;
bAlLowOilR  := fbVat.bAlLowOil;
bAlProbeR   := fbVat.bAlProbe;
bAlNoHeatR  := fbVat.bAlNoHeat;
bAlLiftR    := fbVat.bAlLift;

END_PROGRAM
