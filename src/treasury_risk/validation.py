from __future__ import annotations
import numpy as np

def curve_diagnostics(curve,observed_tenors,observed_par):
    dfs=curve.discount(observed_tenors)
    return {"positive_discount_factors":bool(np.all(dfs>0)),"max_zero_rate":float(np.max(curve.zero_rates)),"min_zero_rate":float(np.min(curve.zero_rates)),"discount_factor_increases":int(np.sum(np.diff(dfs)>0.02))}

def approximation_errors(full,duration,duration_convexity):
    return {"duration_abs_error":abs(duration-full),"duration_pct_error":abs(duration-full)/max(abs(full),1e-12),"duration_convexity_abs_error":abs(duration_convexity-full),"duration_convexity_pct_error":abs(duration_convexity-full)/max(abs(full),1e-12)}

