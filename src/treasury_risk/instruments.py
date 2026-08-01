from __future__ import annotations
from dataclasses import dataclass
from datetime import date
import pandas as pd

@dataclass(frozen=True)
class FixedRateBond:
    instrument_id:str; face_value:float; coupon:float; issue_date:date; maturity_date:date; coupon_frequency:int=2; day_count:str="ACT/ACT"; maturity_bucket:str="intermediate"; synthetic:bool=True
    def schedule(self,settlement:date)->list[date]:
        if settlement>=self.maturity_date: return []
        months=12//self.coupon_frequency; dates=[]; d=pd.Timestamp(self.maturity_date)
        while d.date()>settlement: dates.append(d.date()); d=d-pd.DateOffset(months=months)
        return sorted(dates)
    def previous_coupon(self,settlement:date)->date:
        months=12//self.coupon_frequency; d=pd.Timestamp(self.maturity_date)
        while d.date()>settlement: d=d-pd.DateOffset(months=months)
        return max(d.date(),self.issue_date)

def year_fraction(start:date,end:date,convention="ACT/ACT")->float:
    if convention!="ACT/ACT": raise ValueError("Only ACT/ACT is supported")
    return (end-start).days/365.25

