from datetime import date,timedelta
import numpy as np
import pytest
from treasury_risk.curves import ZeroCurve
from treasury_risk.instruments import FixedRateBond
from treasury_risk.pricing import price_bond
from treasury_risk.sensitivities import instrument_dv01,key_rate_dv01,KEY_RATES
from treasury_risk.scenarios import apply_scenario
from treasury_risk.pnl_attribution import attribute_daily
from treasury_risk.hedging import parallel_hedge,key_rate_hedge
from treasury_risk.limits import evaluate_limits

SET=date(2025,1,2); B=FixedRateBond("B",1000,.04,date(2020,1,1),date(2035,1,1),2)
C=ZeroCurve(np.array([.25,.5,1,2,3,5,7,10,20,30]),np.full(10,.04))

def test_price_falls_when_curve_rises_full_repricing():
    up,_=apply_scenario(C,{"type":"parallel","bp":100})
    assert price_bond(B,SET,up).pv<price_bond(B,SET,C).pv

def test_dv01_positive_and_matches_small_shock():
    dv=instrument_dv01(B,10,SET,C,1); assert dv>0
    up,_=apply_scenario(C,{"type":"parallel","bp":1})
    assert (price_bond(B,SET,C).pv-price_bond(B,SET,up).pv)*10==pytest.approx(dv,rel=.01)

def test_key_rate_dv01_and_reconciliation():
    kr=key_rate_dv01(B,1,SET,C); assert set(kr)==set(KEY_RATES) and all(v>=-1e-6 for v in kr.values())
    assert sum(kr.values())==pytest.approx(instrument_dv01(B,1,SET,C),rel=.08)

def test_scenario_nodes_interpolate():
    s,shock=apply_scenario(C,{"type":"nodes","shocks_bp":{2:10,10:50,30:0}})
    assert shock[list(C.tenors).index(10)]==pytest.approx(.005)

def test_attribution_reconciles():
    c1=ZeroCurve(C.tenors,C.zero_rates+.0002); a=attribute_daily(B,3,SET,SET+timedelta(days=1),C,c1)
    assert a["actual_pnl"]==pytest.approx(a["carry"]+a["rolldown"]+a["curve_movement"]+a["nonlinear"]+a["residual"],abs=1e-9)
    assert a["reconciled"]

def test_parallel_hedge_reduces_target():
    q=parallel_hedge(100,2); assert abs(100+q*2)<1e-12

def test_key_rate_hedge_reduces_norm():
    target={2.:10,5.:20}; A=np.array([[1.,0.],[0.,2.]])
    q=key_rate_hedge(target,A); assert np.linalg.norm(np.array(list(target.values()))+A@q)<1e-5

def test_limit_breach():
    x=evaluate_limits({"dv":11},{"dv":{"operator":"max_abs","value":10,"severity":"high"}})
    assert len(x)==1 and x[0]["status"]=="open"

