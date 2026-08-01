from __future__ import annotations
import sqlite3
from pathlib import Path

def connect(path:Path):
    path.parent.mkdir(parents=True,exist_ok=True); con=sqlite3.connect(path); con.execute("PRAGMA foreign_keys=ON"); return con

def initialize(con, schema_path:Path):
    con.executescript(schema_path.read_text()); con.commit()

def replace_run_outputs(con):
    for t in ["model_validation_results","limit_breaches","hedge_results","pnl_attribution","scenario_results","scenario_definitions","sensitivities","valuations","positions","instruments","discount_factors","processed_curves","raw_yields","data_sources","risk_limits"]:
        con.execute(f"DELETE FROM {t}")
    con.commit()

