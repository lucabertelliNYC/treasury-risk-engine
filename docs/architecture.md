# Architecture overview

## Execution flow

1. `scripts/download_data.py` downloads annual public CSVs and records URL, timestamp and SHA-256 in `data/raw/manifest.json`.
2. `data_pipeline.py` parses dates/tenors, preserves nulls, rejects conflicts and implausible units, and identifies complete dates without forward filling.
3. `bootstrap.py` derives discount factors from decimal par yields. `curves.py` builds the PCHIP zero curve and Nelson-Siegel challenger.
4. `pricing.py` creates dated cash flows and returns dirty/clean price, accrued, YTM, duration and convexity.
5. Risk modules calculate finite-difference sensitivities, full-repricing scenarios, ordered P&L attribution, hedges and limit breaches.
6. `engine.py` writes one atomic logical run to normalized SQLite and publishes machine-readable `reports/summary.json`.
7. Streamlit reads persisted outputs; the report generator reads the same summary/database.

## Reproducibility and failure semantics

Raw files are immutable inputs to analytics and identified by SHA-256. Re-running replaces derived run tables rather than appending duplicates. Download failure exits before a file is written. Analytics fail before presenting completion if data coverage is insufficient. All date selection is backward-looking: the as-of date is the latest complete date, attribution uses ordered adjacent prior dates, and historical stresses are selected only from observations through that as-of date.

