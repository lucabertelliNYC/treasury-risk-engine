from __future__ import annotations
import numpy as np
from .curves import ZeroCurve

def scenario_shock(tenors,definition):
    t=np.asarray(tenors,float)
    if definition["type"]=="parallel": return np.full_like(t,float(definition["bp"])/10000)
    nodes=definition["shocks_bp"]; xs=np.array(sorted(float(k) for k in nodes)); ys=np.array([float(nodes[str(int(x))] if str(int(x)) in nodes else nodes.get(str(x),nodes.get(x))) for x in xs])/10000
    return np.interp(t,xs,ys,left=ys[0],right=ys[-1])

def apply_scenario(curve:ZeroCurve,definition)->tuple[ZeroCurve,np.ndarray]:
    shock=scenario_shock(curve.tenors,definition)
    return ZeroCurve(curve.tenors,curve.zero_rates+shock,curve.model+"_scenario"),shock

