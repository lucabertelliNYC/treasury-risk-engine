# Data dictionary

| Table | Grain | Key measures / units |
|---|---|---|
| `data_sources` | Raw annual file | URL, extraction UTC timestamp, SHA-256, coverage |
| `raw_yields` | Date and source tenor | Original yield in percent; null retained |
| `processed_curves` | Date, numeric tenor, model | Par and continuously compounded zero rates in decimal; derived flag |
| `discount_factors` | Date, tenor, model | Positive unitless discount factor |
| `instruments` | Synthetic instrument | Face USD, decimal coupon, dated conventions |
| `positions` | Instrument and settlement | Quantity |
| `valuations` | Date, instrument, model | Price per 100, accrued USD per bond, market value USD, decimal YTM, durations |
| `sensitivities` | Date, instrument, risk type/key | USD value for configured bump in bp |
| `scenario_definitions` | Scenario | Quantitative JSON shock and historical flag |
| `scenario_results` | Scenario and instrument | Base/shocked MV and approximation/full P&L in USD |
| `pnl_attribution` | Date and instrument | Actual and five components in USD, reconciliation flag |
| `hedge_results` | Mode and hedge instrument | Quantity, market value USD, pre/post target risk |
| `risk_limits` | Demonstrative metric | Operator, limit and severity |
| `limit_breaches` | Breach event | Timestamp, observed/limit values, severity/status |
| `model_validation_results` | Date and validation | Primary/challenger values, difference, status/details |

