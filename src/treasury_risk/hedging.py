from __future__ import annotations
import numpy as np

def parallel_hedge(target_dv01:float,hedge_unit_dv01:float)->float:
    if abs(hedge_unit_dv01)<1e-12: raise ValueError("Hedge instrument has zero DV01")
    return -target_dv01/hedge_unit_dv01

def key_rate_hedge(target:dict[float,float],hedge_matrix:np.ndarray,ridge:float=1e-8)->np.ndarray:
    A=np.asarray(hedge_matrix,float); b=-np.array([target[k] for k in sorted(target)])
    return np.linalg.solve(A.T@A+ridge*np.eye(A.shape[1]),A.T@b)

