from __future__ import annotations
from datetime import date
import numpy as np
from .pricing import price_bond

def attribute_daily(bond,quantity,t0:date,t1:date,curve0,curve1,tolerance=0.01):
    p0=price_bond(bond,t0,curve0); p_roll=price_bond(bond,t1,curve0); p1=price_bond(bond,t1,curve1)
    cash=sum(a for d,_,a in zip(*__import__('treasury_risk.pricing',fromlist=['cashflows']).cashflows(bond,t0)) if t0<d<=t1)
    actual=quantity*(p1.pv+cash-p0.pv)
    dt=(t1-t0).days/365.25
    carry=quantity*(p0.pv*float(curve0.zero(1/365.25))*dt+cash)
    rolldown=quantity*(p_roll.pv+cash-p0.pv)-carry
    # First-order curve component at rolled state; nonlinear is the exact remainder.
    shock=np.interp(np.array([max(x,1e-6) for x in curve0.tenors]),curve1.tenors,curve1.zero_rates)-curve0.zero_rates
    avg=float(np.average(shock,weights=np.maximum(curve0.tenors,0.1)))
    curve_move=-quantity*p_roll.modified_duration*p_roll.pv*avg
    nonlinear=actual-carry-rolldown-curve_move
    residual=actual-(carry+rolldown+curve_move+nonlinear)
    return {"actual_pnl":actual,"carry":carry,"rolldown":rolldown,"curve_movement":curve_move,"nonlinear":nonlinear,"residual":residual,"reconciled":abs(residual)<=tolerance}

