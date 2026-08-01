from pathlib import Path
import json,sqlite3
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak,KeepTogether

ROOT=Path(__file__).resolve().parents[1]; summary=json.loads((ROOT/"reports/summary.json").read_text()); db=sqlite3.connect(ROOT/"data/processed/treasury_risk.db")
out=ROOT/"reports/TreasuryRiskEngine_Report.pdf"; out.parent.mkdir(exist_ok=True)
styles=getSampleStyleSheet(); styles.add(ParagraphStyle(name="Cover",parent=styles["Title"],fontSize=25,leading=31,textColor=colors.HexColor("#12304A"),alignment=TA_CENTER,spaceAfter=18)); styles.add(ParagraphStyle(name="Small",parent=styles["BodyText"],fontSize=8.3,leading=11)); styles["Heading1"].textColor=colors.HexColor("#12304A"); styles["Heading2"].textColor=colors.HexColor("#1A6685")
story=[]
def p(x,style="BodyText"): story.append(Paragraph(x,styles[style])); story.append(Spacer(1,7))
def table(rows,widths=None):
    t=Table(rows,colWidths=widths,repeatRows=1); t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#12304A")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("GRID",(0,0),(-1,-1),.35,colors.HexColor("#AAB7C4")),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F2F6F8")]),("FONTSIZE",(0,0),(-1,-1),8),("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),5),("RIGHTPADDING",(0,0),(-1,-1),5)])); story.append(t); story.append(Spacer(1,10))

story += [Spacer(1,1.1*inch),Paragraph("Treasury Portfolio Risk,<br/>Curve Scenarios & P&amp;L Attribution Engine",styles["Cover"]),Paragraph("Model documentation and validated run report",styles["Heading2"]),Spacer(1,.45*inch)]
table([["As-of date","Data window","Portfolio","Primary model"],[summary["as_of_date"],f"{summary['data_start']} to {summary['data_end']}","Synthetic Treasury-style","Bootstrap + PCHIP"]],[1.15*inch,1.7*inch,1.6*inch,1.5*inch])
p("This report documents a reproducible analytics engine using official public U.S. Treasury par-yield data. The portfolio and hedge instruments are synthetic and are not specific traded CUSIPs. Results are illustrative, not investment advice.","BodyText")
p("Source: home.treasury.gov - Daily Treasury Par Yield Curve Rates. Extraction: 2026-07-31. Currency: USD. Source yields: percent; processed rates: decimal; sensitivities: USD per basis point.","Small")
story.append(PageBreak())

p("1. Executive results","Heading1")
table([["Metric","Validated result"],["Market value",f"${summary['portfolio_market_value_usd']:,.0f}"],["Parallel DV01",f"${summary['portfolio_dv01_usd_per_bp']:,.0f} / bp"],["Worst full-repricing stress",f"{summary['worst_scenario']}: ${summary['worst_scenario_pnl_usd']:,.0f}"],["60-observation actual P&L",f"${summary['pnl_attribution_60_observations']['actual_pnl']:,.0f}"],["Open limit breaches",str(len(summary["breaches"]))],["Complete curve dates",f"{summary['complete_curve_dates']:,}"]],[2.4*inch,3.7*inch])
p("The key-rate DV01 total is ${:,.0f}/bp versus ${:,.0f}/bp parallel DV01. The difference is caused by the finite key-rate grid and boundary tapering, not hidden balancing adjustments.".format(sum(summary["key_rate_dv01"].values()),summary["portfolio_dv01_usd_per_bp"]))
p("2. Data and architecture","Heading1")
p("Official annual CSV files for 2022-2026 are retained in data/raw with URL, extraction time and SHA-256 lineage. Parsing validates dates, recognized tenor labels, percent units, duplicate conflicts, missing observations and plausible values. Missing values remain null; only complete dates enter curve construction.")
p("Treasury changed the official derivation from quasi-cubic Hermite to monotone convex on 2021-12-06. The sample starts in 2022 and therefore avoids spanning that series break. Raw observations and every derived layer are separately identified in normalized SQLite tables.")
story.append(PageBreak())

p("3. Curve and pricing methodology","Heading1")
p("The engine does not treat par yields as zero rates. Bills through one year use annual-effective discounting. Longer par instruments use semiannual coupons; terminal discount factors are solved sequentially with log-linear discount interpolation at intermediate coupon dates. Continuous zero rates are derived as -log(DF)/t and interpolated with PCHIP.")
p("The Nelson-Siegel challenger is fit to bootstrapped zero nodes with bounded nonlinear least squares. Its as-of zero-node RMSE is {:.2f} bp. The primary remains bootstrap-PCHIP because it preserves observed nodes and supports auditability; smoothness alone does not justify the challenger.".format(summary["model_comparison"]["nelson_siegel_zero_rmse"]*10000))
p("Pricing uses dated fixed coupons and principal, ACT/ACT approximated by actual days / 365.25, dirty and clean prices, accrued interest, periodic YTM, Macaulay and modified duration, and convexity. Positive discount factors and finite curves are enforced.")
vals=db.execute("SELECT instrument_id,clean_price,market_value,modified_duration,convexity FROM valuations WHERE curve_date=? AND model='bootstrap_pchip' ORDER BY instrument_id",(summary["as_of_date"],)).fetchall()
table([["Instrument","Clean","Market value","Mod duration","Convexity"]]+[[x[0],f"{x[1]:.3f}",f"${x[2]:,.0f}",f"{x[3]:.2f}",f"{x[4]:.1f}"] for x in vals],[1.1*inch,.8*inch,1.35*inch,1*inch,1*inch])
story.append(PageBreak())

p("4. Risk and scenarios","Heading1")
table([["Key rate","DV01 (USD/bp)"]]+[[k,f"${v:,.0f}"] for k,v in summary["key_rate_dv01"].items()],[2*inch,2*inch])
p("Parallel and localized sensitivities use central finite differences at 1 bp. Each key-rate bump is triangular: it peaks at 2Y, 5Y, 7Y, 10Y, 20Y or 30Y, then tapers linearly to adjacent keys, using 0Y and 40Y boundary anchors.")
sc=sorted(summary["scenario_totals"].items(),key=lambda x:x[1])
table([["Scenario","Full-repricing P&L"]]+[[k,f"${v:,.0f}"] for k,v in sc],[3.6*inch,1.8*inch])
p("Scenario valuation always uses full cash-flow repricing. Duration and duration-convexity outputs are stored as diagnostic approximations; their errors are shown in the dashboard and database by instrument and scenario.")
story.append(PageBreak())

p("5. P&amp;L attribution","Heading1")
a=summary["pnl_attribution_60_observations"]
table([["Component","Cumulative USD"],["Actual P&L",f"${a['actual_pnl']:,.2f}"],["Carry",f"${a['carry']:,.2f}"],["Rolldown",f"${a['rolldown']:,.2f}"],["Curve movement",f"${a['curve_movement']:,.2f}"],["Convexity / nonlinear",f"${a['nonlinear']:,.2f}"],["Unexplained residual",f"${a['residual']:,.10f}"]],[2.7*inch,2*inch])
p("The order is prior valuation, carry, frozen-curve rolldown, first-order curve move, exact nonlinear remainder, then numerical residual. Reconciliation is checked at $0.01 per instrument/day. The near-zero residual establishes arithmetic reconciliation; it does not establish that the economic factor taxonomy is unique.")
p("6. Hedge optimization and limits","Heading1")
ph=summary["parallel_hedge"]; kh=summary["key_rate_hedge"]
p("Parallel hedge: {:.2f} units of {} (market value ${:,.0f}) leaves ${:.6f}/bp scalar DV01. Under the original worst +100 bp stress, P&L moves from ${:,.0f} to ${:,.0f}. It is not a perfect portfolio hedge because curve-shape, basis, liquidity and financing risks remain.".format(ph["quantity"],ph["instrument"],ph["market_value"],ph["post_dv01"],ph["stress_before"],ph["stress_after"]))
p("Multi-key ridge least squares uses synthetic 2Y, 5Y, 10Y and 30Y candidates (aggregate market value ${:,.0f}). The exposure-vector norm falls from ${:,.0f} to ${:,.0f}/bp and the same stress changes from ${:,.0f} to ${:,.0f}. Residual 20Y and 30Y exposures remain material and are disclosed rather than labeled fully hedged.".format(kh["market_value"],kh["pre_norm"],kh["post_norm"],kh["stress_before"],kh["stress_after"]))
p("Limits are purely demonstrative. The run detected {} breaches. Every breach, if present, is persisted with timestamp, metric, observed value, threshold, severity, status and description.".format(len(summary["breaches"])))
story.append(PageBreak())

p("7. Validation and limitations","Heading1")
p("Automated tests cover tenor parsing, missing-data handling, bootstrap and positive discount factors, interpolation, Nelson-Siegel stability, zero/coupon pricing, manual cash-flow PV, accrued interest, duration, convexity, DV01, key-rate reconciliation, full repricing monotonicity, scenario interpolation, attribution reconciliation, hedge risk reduction, limits and SQL schema constraints. The latest executed suite passed 19 tests.")
p("Limitations: synthetic rather than CUSIP-level instruments; no settlement holiday or ex-coupon logic; simplified ACT/ACT; PCHIP extrapolation outside observed nodes; par shocks used as zero shocks for historical scenarios; no bid/ask, funding, collateral, liquidity or transaction costs; unconstrained hedge shorts; attribution nonlinear effect defined as exact remainder. These constraints matter for production deployment.")
p("Reproduction","Heading2"); p("Install with python3 -m pip install -e '.[dev]'. Download with make download. Run the complete validated workflow with make all. Start the dashboard with make dashboard.")

def footer(canvas,doc):
    canvas.saveState(); canvas.setFont("Helvetica",8); canvas.setFillColor(colors.grey); canvas.drawString(.65*inch,.42*inch,"Treasury Risk Engine - synthetic portfolio - generated from persisted run outputs"); canvas.drawRightString(7.85*inch,.42*inch,f"Page {doc.page}"); canvas.restoreState()

doc=SimpleDocTemplate(str(out),pagesize=letter,rightMargin=.65*inch,leftMargin=.65*inch,topMargin=.65*inch,bottomMargin=.65*inch,title="Treasury Portfolio Risk Engine",author="TreasuryRiskEngine")
doc.build(story,onFirstPage=footer,onLaterPages=footer); print(out)
