from datetime import date
import numpy as np
import pytest
from treasury_risk.bootstrap import bootstrap_par_curve
from treasury_risk.curves import ZeroCurve,fit_nelson_siegel
from treasury_risk.instruments import FixedRateBond
from treasury_risk.pricing import price_bond,accrued_interest,cashflows

def test_bootstrap_positive_and_par_repricing():
    t=np.array([.25,.5,1,2,3,5,7,10,20,30]); c=bootstrap_par_curve(t,np.full(len(t),.04))
    assert np.all(c.discount(t)>0) and np.all(np.diff(c.discount(t))<0)
    assert np.max(np.abs(c.zero_rates-np.log(1.02)*2))<0.003

def test_interpolation_and_forward():
    c=ZeroCurve(np.array([1,2,5]),np.array([.03,.035,.04]))
    assert .03<float(c.zero(3))<.04 and float(c.forward(1,2))>0

def test_nelson_siegel_stable():
    t=np.array([.25,.5,1,2,3,5,7,10,20,30]); z=.04-.01*np.exp(-t/3)
    c,p=fit_nelson_siegel(t,z); assert np.sqrt(np.mean((c.zero_rates-z)**2))<1e-3 and np.all(c.discount(t)>0)

def test_zero_coupon_manual_single_cashflow():
    b=FixedRateBond("Z",1000,0,date(2024,1,1),date(2025,1,1),1)
    c=ZeroCurve(np.array([1,2]),np.array([.05,.05])); p=price_bond(b,date(2024,1,1),c)
    _,t,cf=cashflows(b,date(2024,1,1)); assert len(cf)==1
    assert p.pv==pytest.approx(float(cf[0]*np.exp(-.05*t[0])))

def test_coupon_bond_at_par():
    y=.05; z=np.log(1+y)
    b=FixedRateBond("P",1000,y,date(2024,1,1),date(2026,1,1),1)
    c=ZeroCurve(np.array([1,2,3]),np.full(3,z)); p=price_bond(b,date(2024,1,1),c)
    assert p.dirty_price==pytest.approx(100,abs=.03)

def test_accrued_interest_midperiod_and_coupon_date():
    b=FixedRateBond("A",1000,.06,date(2024,1,1),date(2026,1,1),2)
    assert accrued_interest(b,date(2024,4,1))==pytest.approx(15,abs=.2)
    assert accrued_interest(b,date(2024,7,1))==pytest.approx(0,abs=.01)

def test_duration_convexity_positive():
    b=FixedRateBond("D",1000,.04,date(2024,1,1),date(2030,1,1),2)
    p=price_bond(b,date(2025,1,1),ZeroCurve(np.array([1,3,5,10]),np.full(4,.04)))
    assert p.macaulay_duration>p.modified_duration>0 and p.convexity>0

