from __future__ import annotations
from datetime import datetime,timezone

def evaluate_limits(metrics:dict[str,float],limits:dict)->list[dict]:
    breaches=[]
    for name,cfg in limits.items():
        if name not in metrics: continue
        obs=float(metrics[name]); lim=float(cfg["value"]); op=cfg["operator"]
        hit=(abs(obs)>lim) if op=="max_abs" else (obs>lim)
        if hit: breaches.append({"observed_timestamp":datetime.now(timezone.utc).isoformat(),"metric":name,"observed_value":obs,"limit_value":lim,"severity":cfg["severity"],"status":"open","description":f"Demonstrative limit breached: {name} observed {obs:.6g} vs {op} {lim:.6g}"})
    return breaches

