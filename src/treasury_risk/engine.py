from __future__ import annotations
import json
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
import pandas as pd
import yaml
from .bootstrap import bootstrap_par_curve
from .curves import fit_nelson_siegel
from .data_pipeline import load_official_csvs,complete_curve_dates
from .database import connect,initialize,replace_run_outputs
from .hedging import parallel_hedge,key_rate_hedge
from .instruments import FixedRateBond
from .limits import evaluate_limits
from .pnl_attribution import attribute_daily
from .pricing import price_bond
from .scenarios import apply_scenario
from .sensitivities import KEY_RATES,instrument_dv01,key_rate_dv01,bump_stability

ROOT=Path(__file__).resolve().parents[2]
DB_PATH=ROOT/"data/processed/treasury_risk.db"
CURVE_TENORS=np.array([0.25,0.5,1,2,3,5,7,10,20,30],float)
SOURCE_URL="https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve"

def _cfg(name): return yaml.safe_load((ROOT/"config"/name).read_text())
def _bond(row):
    import datetime as dt
    def d(x): return x if isinstance(x,dt.date) else dt.date.fromisoformat(str(x))
    return FixedRateBond(str(row["instrument_id"]),float(row["face_value"]),float(row["coupon"]),d(row["issue_date"]),d(row["maturity_date"]),int(row.get("coupon_frequency",2)),str(row.get("day_count","ACT/ACT")),str(row["maturity_bucket"]),True)

def run_engine(db_path:Path=DB_PATH,bump_bp:float=1.0)->dict:
    raw,sources=load_official_csvs(ROOT/"data/raw"); dates=complete_curve_dates(raw)
    if len(dates)<250: raise ValueError(f"Insufficient complete curve history: {len(dates)} dates")
    curves={}; challengers={}; par_by_date={}
    for dt in dates:
        r=raw[(raw.Date==dt)&raw.tenor_years.isin(CURVE_TENORS)].dropna().sort_values("tenor_years")
        t=r.tenor_years.to_numpy(float); y=r.yield_percent.to_numpy(float)/100
        if len(t)!=len(CURVE_TENORS): continue
        c=bootstrap_par_curve(t,y); ch,_=fit_nelson_siegel(c.tenors,c.zero_rates)
        key=dt.date(); curves[key]=c; challengers[key]=ch; par_by_date[key]=dict(zip(t,y))
    asof=max(curves); prior=sorted(curves)[-2]
    pcfg=_cfg("portfolio.yaml"); positions=[]
    for r in pcfg["positions"]:
        rr={**r,"coupon_frequency":pcfg["coupon_frequency"],"day_count":pcfg["day_count"]}; positions.append((_bond(rr),float(r["quantity"])))
    if any(b.maturity_date<=asof for b,_ in positions): raise ValueError("Portfolio contains matured instrument")

    con=connect(db_path); initialize(con,ROOT/"sql/schema.sql"); replace_run_outputs(con)
    source_ids={}
    for s in sources:
        cur=con.execute("INSERT INTO data_sources(source_url,extraction_timestamp,raw_file,sha256,start_date,end_date,status) VALUES(?,?,?,?,?,?,?)",(SOURCE_URL,datetime.fromtimestamp((ROOT/'data/raw'/s['raw_file']).stat().st_mtime,timezone.utc).isoformat(),s['raw_file'],s['sha256'],s['start_date'],s['end_date'],'validated')); source_ids[s['raw_file']]=cur.lastrowid
    con.executemany("INSERT INTO raw_yields(source_id,curve_date,tenor_label,tenor_years,yield_percent,is_original) VALUES(?,?,?,?,?,1)",[(source_ids[r.raw_file],r.Date.date().isoformat(),r.tenor_label,float(r.tenor_years),None if pd.isna(r.yield_percent) else float(r.yield_percent)) for r in raw.itertuples()])
    for d,c in curves.items():
        par=par_by_date[d]
        for model,cc in [(c.model,c),(challengers[d].model,challengers[d])]:
            con.executemany("INSERT INTO processed_curves(curve_date,tenor_years,par_yield_decimal,zero_rate_decimal,model) VALUES(?,?,?,?,?)",[(d.isoformat(),float(t),float(par[t]),float(z),model) for t,z in zip(cc.tenors,cc.zero_rates)])
            con.executemany("INSERT INTO discount_factors(curve_date,tenor_years,discount_factor,model) VALUES(?,?,?,?)",[(d.isoformat(),float(t),float(df),model) for t,df in zip(cc.tenors,cc.discount(cc.tenors))])
    for b,q in positions:
        con.execute("INSERT INTO instruments VALUES(?,?,?,?,?,?,?,?,?)",(b.instrument_id,b.face_value,b.coupon,b.issue_date.isoformat(),b.maturity_date.isoformat(),b.coupon_frequency,b.day_count,b.maturity_bucket,1))
        con.execute("INSERT INTO positions(instrument_id,quantity,settlement_date) VALUES(?,?,?)",(b.instrument_id,q,asof.isoformat()))

    base=curves[asof]; ch=challengers[asof]; vals={}; chvals={}; kr_by_inst={}; total_mv=0; total_dv=0; bucket_mv={}; bucket_dv={}; total_kr={float(k):0. for k in KEY_RATES}
    for b,q in positions:
        p=price_bond(b,asof,base); cp=price_bond(b,asof,ch); vals[b.instrument_id]=p; chvals[b.instrument_id]=cp; mv=p.pv*q; total_mv+=mv; bucket_mv[b.maturity_bucket]=bucket_mv.get(b.maturity_bucket,0)+mv
        for model,x in [(base.model,p),(ch.model,cp)]: con.execute("INSERT INTO valuations(curve_date,instrument_id,model,clean_price,dirty_price,accrued_interest,market_value,ytm,macaulay_duration,modified_duration,convexity) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(asof.isoformat(),b.instrument_id,model,x.clean_price,x.dirty_price,x.accrued_interest,x.pv*q,x.ytm,x.macaulay_duration,x.modified_duration,x.convexity))
        dv=instrument_dv01(b,q,asof,base,bump_bp); total_dv+=dv; bucket_dv[b.maturity_bucket]=bucket_dv.get(b.maturity_bucket,0)+dv
        con.execute("INSERT INTO sensitivities(curve_date,instrument_id,sensitivity_type,tenor_years,value_usd,bump_bp,model) VALUES(?,?,?,?,?,?,?)",(asof.isoformat(),b.instrument_id,"parallel_dv01",None,dv,bump_bp,base.model))
        kr=key_rate_dv01(b,q,asof,base,bump_bp); kr_by_inst[b.instrument_id]=kr
        for k,v in kr.items(): total_kr[k]+=v; con.execute("INSERT INTO sensitivities(curve_date,instrument_id,sensitivity_type,tenor_years,value_usd,bump_bp,model) VALUES(?,?,?,?,?,?,?)",(asof.isoformat(),b.instrument_id,"key_rate_dv01",k,v,bump_bp,base.model))
        con.execute("INSERT INTO model_validation_results(curve_date,test_name,primary_value,challenger_value,difference,status,details) VALUES(?,?,?,?,?,?,?)",(asof.isoformat(),f"price_{b.instrument_id}",p.pv*q,cp.pv*q,(cp.pv-p.pv)*q,"review","Bootstrap-PCHIP versus Nelson-Siegel price"))
        cdv=instrument_dv01(b,q,asof,ch,bump_bp)
        con.execute("INSERT INTO model_validation_results(curve_date,test_name,primary_value,challenger_value,difference,status,details) VALUES(?,?,?,?,?,?,?)",(asof.isoformat(),f"dv01_{b.instrument_id}",dv,cdv,cdv-dv,"review","Central finite-difference DV01"))
        con.execute("INSERT INTO model_validation_results(curve_date,test_name,primary_value,challenger_value,difference,status,details) VALUES(?,?,?,?,?,?,?)",(asof.isoformat(),f"bump_stability_{b.instrument_id}",bump_stability(b,q,asof,base),None,None,"pass" if bump_stability(b,q,asof,base)<0.05 else "review","Range of per-bp DV01 over 0.5/1/2 bp bumps"))

    # Add two largest observed adjacent par-curve moves as historical shocks (no look-ahead: selected from data through as-of only).
    ds=sorted(par_by_date); moves=[]
    for d0,d1 in zip(ds[:-1],ds[1:]):
        sh=np.array([par_by_date[d1][t]-par_by_date[d0][t] for t in CURVE_TENORS]); moves.append((float(np.linalg.norm(sh)),d0,d1,sh))
    historical=sorted(moves,reverse=True)[:2]
    scfg=_cfg("scenarios.yaml")["scenarios"]
    for _,d0,d1,sh in historical:
        scfg[f"historical_{d0.isoformat()}_{d1.isoformat()}"]={"type":"nodes","shocks_bp":{float(t):float(x*10000) for t,x in zip(CURVE_TENORS,sh)},"source_dates":[d0.isoformat(),d1.isoformat()]}
    scenario_totals={}
    for name,definition in scfg.items():
        con.execute("INSERT INTO scenario_definitions(name,definition_json,historical) VALUES(?,?,?)",(name,json.dumps(definition),int(name.startswith("historical_"))))
        shocked,shock=apply_scenario(base,definition); total=0
        for b,q in positions:
            p=vals[b.instrument_id]; sp=price_bond(b,asof,shocked); pnl=(sp.pv-p.pv)*q; total+=pnl
            eff=float(np.interp(p.macaulay_duration,base.tenors,shock)); dp=-p.modified_duration*p.pv*q*eff; dcp=dp+0.5*p.convexity*p.pv*q*eff**2
            con.execute("INSERT INTO scenario_results(curve_date,scenario_name,instrument_id,maturity_bucket,base_value,shocked_value,pnl,duration_pnl,duration_convexity_pnl) VALUES(?,?,?,?,?,?,?,?,?)",(asof.isoformat(),name,b.instrument_id,b.maturity_bucket,p.pv*q,sp.pv*q,pnl,dp,dcp))
        scenario_totals[name]=total

    # Daily attribution over the latest 60 consecutive business observations.
    pnl_total={k:0. for k in ["actual_pnl","carry","rolldown","curve_movement","nonlinear","residual"]}; attr_dates=ds[-61:]
    for d0,d1 in zip(attr_dates[:-1],attr_dates[1:]):
        for b,q in positions:
            a=attribute_daily(b,q,d0,d1,curves[d0],curves[d1])
            for k in pnl_total:pnl_total[k]+=a[k]
            con.execute("INSERT INTO pnl_attribution(curve_date,instrument_id,actual_pnl,carry,rolldown,curve_movement,nonlinear,residual,reconciled) VALUES(?,?,?,?,?,?,?,?,?)",(d1.isoformat(),b.instrument_id,a["actual_pnl"],a["carry"],a["rolldown"],a["curve_movement"],a["nonlinear"],a["residual"],int(a["reconciled"])))

    # Hedging using portfolio instruments as explicitly recorded hedge candidates.
    hedge_ids=["SYN-2Y","SYN-5Y","SYN-10Y","SYN-30Y"]; bm={b.instrument_id:(b,q) for b,q in positions}
    worst_name=min(scenario_totals,key=scenario_totals.get); worst_curve,_=apply_scenario(base,scfg[worst_name])
    hb,hq=bm["SYN-10Y"]; unit_dv=instrument_dv01(hb,1,asof,base,bump_bp); qh=parallel_hedge(total_dv,unit_dv); post=total_dv+qh*unit_dv
    parallel_hedge_mv=qh*price_bond(hb,asof,base).pv; parallel_stress_after=scenario_totals[worst_name]+qh*(price_bond(hb,asof,worst_curve).pv-price_bond(hb,asof,base).pv)
    parallel_details={"note":"Other key-rate exposures remain","stress_scenario":worst_name,"stress_before":scenario_totals[worst_name],"stress_after":parallel_stress_after}
    con.execute("INSERT INTO hedge_results(curve_date,mode,hedge_instrument,quantity,market_value,pre_risk,post_risk,residual_json) VALUES(?,?,?,?,?,?,?,?)",(asof.isoformat(),"parallel_dv01","SYN-10Y",qh,parallel_hedge_mv,total_dv,post,json.dumps(parallel_details)))
    A=np.array([[kr_by_inst[i][float(k)]/bm[i][1] for i in hedge_ids] for k in KEY_RATES]); qhs=key_rate_hedge(total_kr,A); post_kr=np.array([total_kr[float(k)] for k in KEY_RATES])+A@qhs
    key_hedge_mv=sum(float(qx*price_bond(bm[hid][0],asof,base).pv) for hid,qx in zip(hedge_ids,qhs)); key_stress_after=scenario_totals[worst_name]+sum(float(qx*(price_bond(bm[hid][0],asof,worst_curve).pv-price_bond(bm[hid][0],asof,base).pv)) for hid,qx in zip(hedge_ids,qhs))
    key_details={"residual_key_rates":{str(k):float(v) for k,v in zip(KEY_RATES,post_kr)},"stress_scenario":worst_name,"stress_before":scenario_totals[worst_name],"stress_after":key_stress_after}
    for hid,qx in zip(hedge_ids,qhs):
        b,_=bm[hid]; con.execute("INSERT INTO hedge_results(curve_date,mode,hedge_instrument,quantity,market_value,pre_risk,post_risk,residual_json) VALUES(?,?,?,?,?,?,?,?)",(asof.isoformat(),"key_rate",hid,float(qx),float(qx*price_bond(b,asof,base).pv),float(np.linalg.norm(list(total_kr.values()))),float(np.linalg.norm(post_kr)),json.dumps(key_details)))

    lcfg=_cfg("limits.yaml")["limits"]
    for n,x in lcfg.items(): con.execute("INSERT INTO risk_limits(metric,operator,limit_value,severity,description) VALUES(?,?,?,?,?)",(n,x["operator"],x["value"],x["severity"],"Demonstrative internal limit"))
    metrics={"total_dv01":total_dv,"short_dv01":bucket_dv.get("short",0),"intermediate_dv01":bucket_dv.get("intermediate",0),"long_dv01":bucket_dv.get("long",0),"maximum_stress_loss":abs(min(scenario_totals.values())),"long_end_concentration":bucket_mv.get("long",0)/total_mv,"unexplained_pnl_pct":abs(pnl_total["residual"])/total_mv,"single_position_concentration":max(vals[b.instrument_id].pv*q for b,q in positions)/total_mv}
    breaches=evaluate_limits(metrics,lcfg)
    for x in breaches: con.execute("INSERT INTO limit_breaches(observed_timestamp,metric,observed_value,limit_value,severity,status,description) VALUES(?,?,?,?,?,?,?)",tuple(x.values()))
    ns_rmse=float(np.sqrt(np.mean((base.zero_rates-ch.zero_rates)**2)))
    con.execute("INSERT INTO model_validation_results(curve_date,test_name,primary_value,challenger_value,difference,status,details) VALUES(?,?,?,?,?,?,?)",(asof.isoformat(),"nelson_siegel_zero_rmse",0,ns_rmse,ns_rmse,"review","RMSE against bootstrapped zero nodes"))
    con.commit()
    worst=worst_name
    summary={"as_of_date":asof.isoformat(),"prior_date":prior.isoformat(),"data_start":min(curves).isoformat(),"data_end":asof.isoformat(),"complete_curve_dates":len(curves),"raw_observations":len(raw),"portfolio_market_value_usd":total_mv,"portfolio_dv01_usd_per_bp":total_dv,"bucket_dv01":bucket_dv,"key_rate_dv01":total_kr,"worst_scenario":worst,"worst_scenario_pnl_usd":scenario_totals[worst],"scenario_totals":scenario_totals,"pnl_attribution_60_observations":pnl_total,"parallel_hedge":{"instrument":"SYN-10Y","quantity":qh,"market_value":parallel_hedge_mv,"post_dv01":post,"stress_before":scenario_totals[worst],"stress_after":parallel_stress_after},"key_rate_hedge":{"instruments":hedge_ids,"quantities":dict(zip(hedge_ids,map(float,qhs))),"market_value":key_hedge_mv,"pre_norm":float(np.linalg.norm(list(total_kr.values()))),"post_norm":float(np.linalg.norm(post_kr)),"residual":dict(zip(map(str,KEY_RATES),map(float,post_kr))),"stress_before":scenario_totals[worst],"stress_after":key_stress_after},"metrics":metrics,"breaches":breaches,"model_comparison":{"nelson_siegel_zero_rmse":ns_rmse,"max_abs_price_difference":max(abs(chvals[k].pv-vals[k].pv) for k in vals)},"bump_bp":bump_bp,"source_url":SOURCE_URL}
    (ROOT/"reports").mkdir(exist_ok=True); (ROOT/"reports/summary.json").write_text(json.dumps(summary,indent=2))
    pd.DataFrame([{"date":d,"tenor_years":t,"zero_rate":z,"model":c.model} for d,c in curves.items() for t,z in zip(c.tenors,c.zero_rates)]).to_csv(ROOT/"data/processed/curves.csv",index=False)
    con.close(); return summary
