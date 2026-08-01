from __future__ import annotations
import argparse,json
from .database import connect,initialize
from .engine import ROOT,DB_PATH,run_engine

def main():
    p=argparse.ArgumentParser(description="Treasury Risk Engine"); sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("init-db"); run=sub.add_parser("run"); run.add_argument("--bump-bp",type=float,default=1.0); sub.add_parser("clean-results")
    a=p.parse_args()
    if a.command=="init-db":
        c=connect(DB_PATH); initialize(c,ROOT/"sql/schema.sql"); c.close(); print(DB_PATH)
    elif a.command=="run": print(json.dumps(run_engine(bump_bp=a.bump_bp),indent=2))
    else:
        for x in [DB_PATH,ROOT/"reports/summary.json",ROOT/"data/processed/curves.csv"]:
            if x.exists(): x.unlink()

if __name__=="__main__": main()

