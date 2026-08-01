import pandas as pd
import pytest
from treasury_risk.data_pipeline import parse_tenor,complete_curve_dates

def test_parse_tenor():
    assert parse_tenor("6 Mo")==0.5 and parse_tenor("30 Yr")==30
    with pytest.raises(ValueError): parse_tenor("9 Fortnights")

def test_complete_dates_do_not_fill_missing():
    req=(1,2); df=pd.DataFrame({"Date":pd.to_datetime(["2024-01-01"]*2+["2024-01-02"]*2),"tenor_years":[1,2,1,2],"yield_percent":[4,5,4,None]})
    assert list(complete_curve_dates(df,req))==[pd.Timestamp("2024-01-01")]

def test_complete_dates_no_lookahead():
    df=pd.DataFrame({"Date":pd.to_datetime(["2024-01-01","2024-01-01","2025-01-01","2025-01-01"]),"tenor_years":[1,2,1,2],"yield_percent":[4,5,9,9]})
    early=df[df.Date<=pd.Timestamp("2024-12-31")]
    assert max(complete_curve_dates(early,(1,2)))<=pd.Timestamp("2024-12-31")

