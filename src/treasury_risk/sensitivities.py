from __future__ import annotations
from datetime import date
import numpy as np
from .curves import ZeroCurve
from .instruments import FixedRateBond
from .pricing import price_bond

KEY_RATES=np.array([2.,5.,7.,10.,20.,30.])

def instrument_dv01(bond:FixedRateBond,quantity:float,settlement:date,curve:ZeroCurve,bump_bp:float=1.0)->float:
    up=ZeroCurve(curve.tenors,curve.zero_rates+bump_bp/10000,curve.model)
    dn=ZeroCurve(curve.tenors,curve.zero_rates-bump_bp/10000,curve.model)
    return quantity*(price_bond(bond,settlement,dn).pv-price_bond(bond,settlement,up).pv)/2

def key_rate_shock(tenors,key:float,bump_bp:float=1.0,keys=KEY_RATES):
    keys=np.asarray(keys,float); i=int(np.where(keys==key)[0][0]); left=0 if i==0 else keys[i-1]; right=40 if i==len(keys)-1 else keys[i+1]
    return np.interp(np.asarray(tenors,float),[left,key,right],[0,bump_bp/10000,0],left=0,right=0)

def key_rate_dv01(bond,quantity,settlement,curve,bump_bp:float=1.0,keys=KEY_RATES):
    out={}
    for k in keys:
        s=key_rate_shock(curve.tenors,k,bump_bp,keys)
        up=ZeroCurve(curve.tenors,curve.zero_rates+s,curve.model); dn=ZeroCurve(curve.tenors,curve.zero_rates-s,curve.model)
        out[float(k)]=quantity*(price_bond(bond,settlement,dn).pv-price_bond(bond,settlement,up).pv)/2
    return out

def bump_stability(bond,quantity,settlement,curve):
    vals=[instrument_dv01(bond,quantity,settlement,curve,b) / b for b in (0.5,1,2)]
    return max(vals)-min(vals)

