from __future__ import annotations
import hashlib,json,urllib.request
from datetime import datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]; out=ROOT/"data/raw"; out.mkdir(parents=True,exist_ok=True)
manifest=[]
for year in range(2022,datetime.now().year+1):
    url=f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv"
    path=out/f"treasury_yield_curve_{year}.csv"
    print(f"Downloading official Treasury curve for {year}...",flush=True)
    try:
        with urllib.request.urlopen(url,timeout=60) as r: data=r.read()
    except Exception as e: raise SystemExit(f"Official Treasury download failed for {year}; no substitute data created: {e}")
    if not data.startswith(b"Date,") or len(data)<100: raise SystemExit(f"Invalid response for {year}")
    path.write_bytes(data); manifest.append({"url":url,"file":path.name,"extracted_at":datetime.now(timezone.utc).isoformat(),"sha256":hashlib.sha256(data).hexdigest()})
    print(f"  saved {path.name} ({len(data):,} bytes)",flush=True)
(out/"manifest.json").write_text(json.dumps(manifest,indent=2)); print(f"Downloaded {len(manifest)} official files")
