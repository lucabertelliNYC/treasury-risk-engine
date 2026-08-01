from __future__ import annotations
import numpy as np
from scipy.optimize import brentq
from .curves import ZeroCurve

def bootstrap_par_curve(tenors,par_rates)->ZeroCurve:
    """Bootstrap continuously-compounded zeros from decimal par yields.

    Bills up to one year use annual effective compounding. Coupon tenors assume
    semiannual par instruments and solve each terminal discount factor, with
    log-linear interpolation of unknown intermediate coupon-date DFs.
    """
    ts=np.asarray(tenors,float); ys=np.asarray(par_rates,float); order=np.argsort(ts); ts=ts[order]; ys=ys[order]
    if np.any(~np.isfinite(ys)) or np.any(ys<=-0.99): raise ValueError("Invalid par yields")
    known_t=[]; known_d=[]
    for T,y in zip(ts,ys):
        if T<=1:
            D=(1+y)**(-T)
        else:
            c=y/2
            pay=np.arange(0.5,T+1e-9,0.5); pay=pay[pay<=T+1e-8]
            if abs(pay[-1]-T)>1e-6: pay=np.r_[pay,T]
            prev_t=known_t[-1]; prev_log=np.log(known_d[-1])
            def objective(DT):
                vals=[]
                for x in pay:
                    if x<=prev_t:
                        vals.append(np.exp(np.interp(x,known_t,np.log(known_d))))
                    else: vals.append(np.exp(np.interp(x,[prev_t,T],[prev_log,np.log(DT)])))
                vals=np.asarray(vals); return c*vals[:-1].sum()+(1+c)*vals[-1]-1
            D=brentq(objective,1e-6,2.0)
        if D<=0: raise ValueError("Non-positive discount factor")
        known_t.append(float(T)); known_d.append(float(D))
    zeros=-np.log(known_d)/np.asarray(known_t)
    return ZeroCurve(np.asarray(known_t),zeros)

