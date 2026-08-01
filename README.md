# Treasury Portfolio Risk, Curve Scenarios & P&L Attribution Engine

A production-style, reproducible Python analytics project for a **synthetic** fixed-rate U.S. Treasury portfolio. It ingests official U.S. Treasury par-yield data, bootstraps zero curves, prices cash flows, measures DV01/key-rate risk, performs full-repricing stresses, attributes daily P&L, optimizes hedges, and persists demonstrative risk-limit monitoring in SQLite.

## Executive snapshot (2026-07-30)

| Metric | Result |
|---|---:|
| Portfolio market value | $12,881,637 |
| Parallel DV01 | $8,197 / bp |
| Key-rate DV01 sum | $8,082 / bp |
| Worst configured stress | Parallel +100 bp: -$773,892 (-6.01%) |
| 60-observation actual P&L | -$52,112 |
| Attribution residual | $0.00 (floating-point scale) |
| Parallel hedge residual DV01 | $0.00 / bp (other curve risks remain) |
| Key-rate hedge vector norm | $3,632 → $1,040 / bp |
| Demonstrative limit breaches | 0 |
| Test suite | 19 passed |

These are model outputs for an illustrative synthetic portfolio, not trading recommendations or observed returns of a real fund.

## Architecture

```text
Official Treasury CSV -> validation/raw lineage -> bootstrap/PCHIP + Nelson-Siegel
                     -> pricing -> risk/scenarios/attribution/hedges/limits
                     -> normalized SQLite -> Streamlit dashboard + PDF report
```

The primary model bootstraps discount factors from **par yields** (never treating them as zero rates), converts them to continuously compounded zero rates, then uses shape-preserving PCHIP interpolation. Nelson-Siegel is a challenger: it is smoother but does not exactly preserve every observed node, so complexity is not selected automatically.

## Reproduce

```bash
cd TreasuryRiskEngine
python3 -m pip install -e '.[dev]'
make download     # needs public internet access
make all          # database, analytics, tests, PDF report
make dashboard    # opens Streamlit
```

Python 3.9 or later is supported; the included workflow has been verified with Python 3.9.6.

Individual commands: `make init-db`, `make pipeline`, `make test`, `make report`, `make dashboard`. The pipeline fails if official raw files are absent, malformed, conflicting, or provide fewer than 250 complete curve dates. It never manufactures substitute data.

## Data

- Source: [U.S. Treasury Daily Treasury Par Yield Curve Rates](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve).
- Files: official annual CSVs for 2022 through 2026 (through 2026-07-30), extracted 2026-07-31.
- Coverage used: 1,143 complete business-date curves from 2022-01-03 through 2026-07-30; 15,253 raw tenor observations retained.
- Units: source values are percent. Processed par/zero rates are decimal; sensitivities are USD per bp.
- Missing values remain null in `raw_yields`; a date is excluded from curve construction unless all required nodes are present.

On 2021-12-06 Treasury replaced its quasi-cubic Hermite spline with a monotone-convex method. The project starts in 2022, so the modeled sample is entirely post-break. See [Treasury methodology](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology).

## Controls and validation

- Central finite differences at configurable 1 bp, including 0.5/1/2 bp stability checks.
- Triangular key-rate bumps at 2Y/5Y/7Y/10Y/20Y/30Y; the sum reconciles to parallel DV01 within about 1.4% for this portfolio.
- Full repricing for every scenario; duration and duration-convexity are retained only as approximations for validation.
- P&L decomposition is order-explicit and reconciled per instrument/date to $0.01.
- Historical shocks are chosen only from adjacent observations available on or before the as-of date.
- SQLite foreign keys, uniqueness constraints, checks and indexed date/model access paths.

## Repository guide

- [`docs/architecture.md`](docs/architecture.md): components and execution flow.
- [`docs/model_documentation.md`](docs/model_documentation.md): curve, pricing, risk, attribution, validation and limitations.
- [`docs/data_dictionary.md`](docs/data_dictionary.md): database entities and units.
- [`config/`](config/): editable synthetic positions, scenarios and demonstrative limits.
- [`sql/schema.sql`](sql/schema.sql): normalized schema.
- [`dashboard/app.py`](dashboard/app.py): ten-page interactive dashboard.
- [`reports/TreasuryRiskEngine_Report.pdf`](reports/TreasuryRiskEngine_Report.pdf): rendered and visually checked report.

## Important limitations

The portfolio and hedge instruments are synthetic generic Treasury-style bonds, not traded CUSIPs. Pricing omits Treasury settlement-calendar holidays, ex-coupon conventions, financing, liquidity, taxes and bid/ask. ACT/ACT is implemented as actual days divided by 365.25 rather than full ICMA stub logic. Bootstrap assumes semiannual par instruments beyond one year and annual-effective bills up to one year. Par-rate historical moves are applied as zero-rate shocks in historical stress scenarios, an explicit approximation. Nelson-Siegel is diagnostic only. Hedge quantities are unconstrained and can imply shorts; costs are market value, not implementation cost.
