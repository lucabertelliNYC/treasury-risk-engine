from pathlib import Path
from treasury_risk.database import connect,initialize

def test_schema_and_constraints(tmp_path):
    c=connect(tmp_path/"x.db"); initialize(c,Path(__file__).parents[1]/"sql/schema.sql")
    tables={x[0] for x in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    required={"data_sources","raw_yields","processed_curves","discount_factors","instruments","positions","valuations","sensitivities","scenario_definitions","scenario_results","pnl_attribution","hedge_results","risk_limits","limit_breaches","model_validation_results"}
    assert required<=tables; c.close()

