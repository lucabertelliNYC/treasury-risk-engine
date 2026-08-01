from __future__ import annotations
import hashlib
from pathlib import Path
import pandas as pd

TENORS = {"1 Mo":1/12,"1.5 Month":1.5/12,"2 Mo":2/12,"3 Mo":0.25,"4 Mo":1/3,"6 Mo":0.5,"1 Yr":1.0,"2 Yr":2.0,"3 Yr":3.0,"5 Yr":5.0,"7 Yr":7.0,"10 Yr":10.0,"20 Yr":20.0,"30 Yr":30.0}

def parse_tenor(label: str) -> float:
    if label not in TENORS:
        raise ValueError(f"Unknown Treasury tenor: {label}")
    return TENORS[label]

def load_official_csvs(raw_dir: Path) -> tuple[pd.DataFrame,list[dict]]:
    files=sorted(raw_dir.glob("treasury_yield_curve_*.csv"))
    if not files: raise FileNotFoundError("No official Treasury CSV files found; run make download")
    frames=[]; sources=[]
    for path in files:
        if path.stat().st_size < 100: raise ValueError(f"Raw file is empty/invalid: {path}")
        b=path.read_bytes(); df=pd.read_csv(path)
        if "Date" not in df: raise ValueError(f"Date column missing in {path}")
        df["Date"]=pd.to_datetime(df["Date"],errors="raise").dt.normalize()
        cols=[c for c in TENORS if c in df.columns]
        if len(cols)<8: raise ValueError(f"Too few recognized tenors in {path}: {cols}")
        long=df.melt(id_vars="Date",value_vars=cols,var_name="tenor_label",value_name="yield_percent")
        long["yield_percent"]=pd.to_numeric(long["yield_percent"],errors="coerce")
        long["tenor_years"]=long.tenor_label.map(TENORS)
        long["raw_file"]=path.name
        frames.append(long)
        sources.append({"raw_file":path.name,"sha256":hashlib.sha256(b).hexdigest(),"start_date":df.Date.min().date().isoformat(),"end_date":df.Date.max().date().isoformat()})
    out=pd.concat(frames,ignore_index=True)
    dup=out.duplicated(["Date","tenor_label"],keep=False)
    if dup.any():
        # Year files can overlap only if upstream changed; exact duplicates are deduplicated, conflicts fail.
        g=out[dup].groupby(["Date","tenor_label"]).yield_percent.nunique(dropna=False)
        if (g>1).any(): raise ValueError("Conflicting duplicate Treasury observations")
        out=out.drop_duplicates(["Date","tenor_label"])
    if ((out.yield_percent.dropna() < -5)|(out.yield_percent.dropna()>25)).any(): raise ValueError("Implausible yield percentage")
    return out.sort_values(["Date","tenor_years"]),sources

def complete_curve_dates(data: pd.DataFrame, required=(0.25,0.5,1,2,3,5,7,10,20,30)) -> pd.DatetimeIndex:
    available=data.dropna().groupby("Date").tenor_years.apply(set)
    return pd.DatetimeIndex([d for d,s in available.items() if set(required).issubset(s)])

