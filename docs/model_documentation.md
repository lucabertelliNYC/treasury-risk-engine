# Model documentation

## Curve methodology

The input is the official Treasury **par** curve. For maturities up to one year, the engine maps an annual-effective par rate to a discount factor. Beyond one year it assumes semiannual coupon par instruments and solves terminal discount factors sequentially, using log-linear discount-factor interpolation at coupon dates inside the current bootstrap interval. Positive discount factors are mandatory. Continuously compounded zero rates are `-log(DF)/t`; PCHIP provides the primary shape-preserving zero interpolation. Forward rates are log-discount slopes.

Nelson-Siegel is fit by bounded nonlinear least squares to bootstrapped zero nodes. On 2026-07-30 its node RMSE is 9.46 bp and maximum per-bond price difference is $15.62 per $1,000. The primary bootstrap-PCHIP model is retained because it preserves observed par information more faithfully and is easier to audit.

Treasury itself changed its official curve derivation on 2021-12-06 from quasi-cubic Hermite to monotone convex. All project observations are post-change; older observations should be treated as a methodological series break if the configured sample is extended.

## Pricing

Cash flows are generated backward from maturity at the configured frequency. Times use ACT/ACT approximated by actual days / 365.25. Dirty value is discounted cash-flow PV; accrued is the fraction of the coupon period elapsed; clean price is dirty price less accrued per 100. YTM is the periodic-compounding root that reproduces dirty PV. Macaulay duration is PV-weighted time, modified duration divides by `1+y/f`, and convexity uses the standard periodic formula.

## Sensitivity and scenario methodology

DV01 is `(PV_down - PV_up)/2` using central 1 bp shifts. A positive long-bond DV01 therefore means value falls when yields rise. Key-rate shocks are triangular: 1 bp at a named key, zero at adjacent keys, linearly interpolated between them, with 0Y and 40Y boundary anchors. The 2Y/5Y/7Y/10Y/20Y/30Y sum is $8,082 versus $8,197 parallel DV01; the 1.4% gap reflects uncovered sub-2Y and beyond-30Y interpolation regions.

Every scenario uses full repricing. The approximation comparison uses the shock interpolated at instrument Macaulay duration: `-modified_duration * MV * dy`, then adds `0.5 * convexity * MV * dy^2`. This is diagnostic, not scenario valuation. Historical scenarios are the two largest adjacent par-curve vector moves in the available sample and are applied to zero nodes as an explicit approximation.

## P&L attribution

Order matters. For each adjacent observation and instrument: (1) actual dirty-value change plus interim cash; (2) carry from prior dirty value at the prior overnight zero rate plus cash; (3) rolldown as next-date valuation on the frozen prior curve after carry; (4) first-order curve movement at the rolled state; (5) nonlinear effect as the exact remaining repricing effect; (6) numerical residual. The identity is checked to $0.01 per instrument/day and persisted.

Over the latest 60 observations: actual P&L -$52,112; carry $403,314; rolldown -$259,608; curve movement -$175,109; nonlinear -$20,708; residual approximately zero.

## Hedging and limits

Parallel hedging shorts 11,140.25 units of the synthetic 10Y and neutralizes the scalar DV01 by construction, while leaving curve-shape risk. Multi-key hedging uses ridge-stabilized least squares with synthetic 2Y/5Y/10Y/30Y portfolio instruments; key-rate vector norm falls from $3,632 to $1,040 per bp, with material residual 20Y and 30Y risk. Limits are deliberately illustrative, not regulatory or investment limits. No configured limits were breached on the run.

## Assumptions and limitations

Synthetic bonds are not executable CUSIPs. Coupon schedules omit business-day adjustment and ex-coupon rules. The day count is simplified. Curves extrapolate PCHIP zero rates outside observed nodes. Treasury rates are indicative constant-maturity par yields, not transaction prices. No bid/ask, liquidity, funding or collateral effects are modeled. Hedge optimization is unconstrained and ignores transaction costs. Nonlinear attribution is defined as a residual repricing bucket, so a tiny unexplained residual demonstrates numerical reconciliation, not economic model completeness.

