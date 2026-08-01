from __future__ import annotations
from dataclasses import dataclass
from datetime import date
import numpy as np
from scipy.optimize import brentq
from .instruments import FixedRateBond,year_fraction
from .curves import ZeroCurve

@dataclass
class PriceResult:
    clean_price:float; dirty_price:float; accrued_interest:float; pv:float; ytm:float; macaulay_duration:float; modified_duration:float; convexity:float

def cashflows(bond:FixedRateBond,settlement:date):
    dates=bond.schedule(settlement); amounts=np.full(len(dates),bond.face_value*bond.coupon/bond.coupon_frequency)
    if len(amounts): amounts[-1]+=bond.face_value
    times=np.array([year_fraction(settlement,d) for d in dates])
    return dates,times,amounts

def accrued_interest(bond:FixedRateBond,settlement:date)->float:
    if settlement<=bond.issue_date or settlement>=bond.maturity_date:return 0.0
    prev=bond.previous_coupon(settlement); nxt=(__import__('pandas').Timestamp(prev)+__import__('pandas').DateOffset(months=12//bond.coupon_frequency)).date()
    frac=(settlement-prev).days/(nxt-prev).days
    return bond.face_value*bond.coupon/bond.coupon_frequency*frac

def price_bond(bond:FixedRateBond,settlement:date,curve:ZeroCurve)->PriceResult:
    _,t,cf=cashflows(bond,settlement)
    if not len(t): raise ValueError("Bond matured at settlement")
    pv=float(np.sum(cf*curve.discount(t))); ai=accrued_interest(bond,settlement); dirty=100*pv/bond.face_value; clean=dirty-100*ai/bond.face_value
    f=bond.coupon_frequency
    def eq(y): return np.sum(cf/(1+y/f)**(f*t))-pv
    y=float(brentq(eq,-0.95*f,2.0))
    weights=cf/(1+y/f)**(f*t); mac=float(np.sum(t*weights)/pv); mod=mac/(1+y/f)
    conv=float(np.sum(cf*t*(t+1/f)/(1+y/f)**(f*t+2))/pv)
    return PriceResult(clean,dirty,ai,pv,y,mac,mod,conv)

