from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import least_squares

@dataclass
class ZeroCurve:
    tenors: np.ndarray
    zero_rates: np.ndarray
    model: str="bootstrap_pchip"
    def __post_init__(self):
        self.tenors=np.asarray(self.tenors,float); self.zero_rates=np.asarray(self.zero_rates,float)
        if np.any(np.diff(self.tenors)<=0) or np.any(~np.isfinite(self.zero_rates)): raise ValueError("Invalid zero curve")
        self._interp=PchipInterpolator(np.r_[0,self.tenors],np.r_[self.zero_rates[0],self.zero_rates],extrapolate=True)
    def zero(self,t): return np.asarray(self._interp(np.maximum(np.asarray(t,float),0)),float)
    def discount(self,t):
        t=np.asarray(t,float); d=np.exp(-self.zero(t)*t)
        if np.any(d<=0) or np.any(~np.isfinite(d)): raise ValueError("Invalid discount factors")
        return d
    def forward(self,t1,t2): return (np.log(self.discount(t1))-np.log(self.discount(t2)))/(np.asarray(t2)-np.asarray(t1))
    def bumped(self,nodes,bumps_bp):
        nodes=np.asarray(nodes,float); bumps=np.asarray(bumps_bp,float)/10000
        shock=np.interp(self.tenors,nodes,bumps,left=bumps[0],right=bumps[-1])
        return ZeroCurve(self.tenors,self.zero_rates+shock,self.model+"_bumped")

def nelson_siegel(t,b0,b1,b2,tau):
    t=np.asarray(t,float); x=np.maximum(t/tau,1e-8); l1=(1-np.exp(-x))/x; return b0+b1*l1+b2*(l1-np.exp(-x))

def fit_nelson_siegel(tenors,zero_rates)->tuple[ZeroCurve,np.ndarray]:
    tenors=np.asarray(tenors,float); z=np.asarray(zero_rates,float)
    res=least_squares(lambda p:nelson_siegel(tenors,*p)-z,x0=[z[-1],z[0]-z[-1],0.01,2.0],bounds=([-0.05,-0.2,-0.2,0.05],[0.2,0.2,0.2,30]))
    if not res.success: raise ValueError("Nelson-Siegel fit failed")
    return ZeroCurve(tenors,nelson_siegel(tenors,*res.x),"nelson_siegel"),res.x

