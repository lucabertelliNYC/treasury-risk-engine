from pathlib import Path
import json,sqlite3,sys
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/"src"))
DB=ROOT/"data/processed/treasury_risk.db"
st.set_page_config(page_title="Treasury Risk Engine",page_icon="📈",layout="wide")
st.markdown("""<style>.block-container{padding-top:1.4rem}.stMetric{background:#f6f8fb;border:1px solid #dbe2ea;padding:12px;border-radius:8px}</style>""",unsafe_allow_html=True)
if not DB.exists(): st.error("Database missing. Run `make all` first."); st.stop()
con=sqlite3.connect(DB)
summary=json.loads((ROOT/"reports/summary.json").read_text())
pages=["Portfolio Overview","Yield Curve Explorer","Curve Model Comparison","Pricing and Cash Flows","DV01 and Key-Rate Risk","Scenario Analysis","P&L Attribution","Model Validation","Limits and Breaches","Hedge Simulator"]
page=st.sidebar.radio("Navigation",pages)
st.sidebar.caption(f"As of: {summary['as_of_date']}\n\nSource: U.S. Treasury\n\nPrimary curve: Bootstrap + PCHIP\n\nCurrency: USD\n\nBump: {summary['bump_bp']} bp")
st.title(page)
st.caption("Synthetic portfolio (not specific traded CUSIPs) | Official Daily Treasury Par Yield Curve Rates | Rates stored as decimals; charts shown in percent/bp")

def sql(q,p=()): return pd.read_sql_query(q,con,params=p)
asof=summary["as_of_date"]

if page=="Portfolio Overview":
    a,b,c,d=st.columns(4); a.metric("Market value",f"${summary['portfolio_market_value_usd']:,.0f}"); b.metric("DV01",f"${summary['portfolio_dv01_usd_per_bp']:,.0f}/bp"); c.metric("Worst stress",f"${summary['worst_scenario_pnl_usd']:,.0f}"); d.metric("Open breaches",len(summary["breaches"]))
    v=sql("SELECT v.instrument_id,i.maturity_bucket,p.quantity,v.market_value,v.clean_price,v.modified_duration FROM valuations v JOIN instruments i USING(instrument_id) JOIN positions p USING(instrument_id) WHERE v.curve_date=? AND v.model='bootstrap_pchip'",(asof,))
    st.plotly_chart(px.bar(v,x="instrument_id",y="market_value",color="maturity_bucket",title="Market value by instrument"),use_container_width=True); st.dataframe(v,width="stretch",hide_index=True)
elif page=="Yield Curve Explorer":
    dates=sql("SELECT DISTINCT curve_date FROM processed_curves ORDER BY curve_date").curve_date.tolist(); selected=st.select_slider("Curve date",dates,value=dates[-1])
    c=sql("SELECT tenor_years,par_yield_decimal,zero_rate_decimal FROM processed_curves WHERE curve_date=? AND model='bootstrap_pchip' ORDER BY tenor_years",(selected,)); c[["par_yield_decimal","zero_rate_decimal"]]*=100
    fig=go.Figure(); fig.add_scatter(x=c.tenor_years,y=c.par_yield_decimal,name="Par yield",mode="lines+markers"); fig.add_scatter(x=c.tenor_years,y=c.zero_rate_decimal,name="Zero rate",mode="lines+markers"); fig.update_layout(yaxis_title="Percent",xaxis_title="Tenor (years)"); st.plotly_chart(fig,use_container_width=True)
    missing=sql("SELECT COUNT(*) n FROM raw_yields WHERE yield_percent IS NULL").n.iloc[0]; st.info(f"Original missing observations retained (not silently filled): {missing:,}")
elif page=="Curve Model Comparison":
    c=sql("SELECT tenor_years,zero_rate_decimal,model FROM processed_curves WHERE curve_date=? ORDER BY tenor_years",(asof,)); c.zero_rate_decimal*=100
    st.plotly_chart(px.line(c,x="tenor_years",y="zero_rate_decimal",color="model",markers=True,labels={"zero_rate_decimal":"Zero rate (%)"}),use_container_width=True)
    st.metric("Nelson-Siegel zero-node RMSE",f"{summary['model_comparison']['nelson_siegel_zero_rmse']*10000:.2f} bp"); st.caption("Primary remains bootstrap-PCHIP: it exactly respects market par nodes and is transparent. Nelson-Siegel is a smooth challenger, not automatically preferred.")
elif page=="Pricing and Cash Flows":
    v=sql("SELECT v.*,i.maturity_date,i.coupon_decimal,i.coupon_frequency FROM valuations v JOIN instruments i USING(instrument_id) WHERE curve_date=? AND model='bootstrap_pchip'",(asof,)); choice=st.selectbox("Instrument",v.instrument_id)
    r=v[v.instrument_id==choice].iloc[0]; cols=st.columns(4); cols[0].metric("Clean price",f"{r.clean_price:.4f}"); cols[1].metric("Dirty price",f"{r.dirty_price:.4f}"); cols[2].metric("Accrued",f"${r.accrued_interest:.4f}"); cols[3].metric("YTM",f"{r.ytm:.3%}")
    dates=pd.date_range(pd.Timestamp(asof),pd.Timestamp(r.maturity_date),freq=pd.DateOffset(months=int(12/r.coupon_frequency)))[1:]; amounts=np.full(len(dates),1000*r.coupon_decimal/r.coupon_frequency); amounts[-1]+=1000
    st.plotly_chart(px.bar(x=dates,y=amounts,labels={"x":"Payment date","y":"Cash flow (USD per bond)"}),use_container_width=True)
elif page=="DV01 and Key-Rate Risk":
    s=sql("SELECT instrument_id,sensitivity_type,tenor_years,value_usd FROM sensitivities WHERE curve_date=?",(asof,)); parallel=s[s.sensitivity_type=="parallel_dv01"]
    st.plotly_chart(px.bar(parallel,x="instrument_id",y="value_usd",title="Instrument DV01",labels={"value_usd":"USD per bp"}),use_container_width=True)
    kr=s[s.sensitivity_type=="key_rate_dv01"].groupby("tenor_years",as_index=False).value_usd.sum(); st.plotly_chart(px.bar(kr,x="tenor_years",y="value_usd",title="Portfolio key-rate DV01",labels={"value_usd":"USD per bp"}),use_container_width=True)
    st.caption(f"Key-rate sum ${kr.value_usd.sum():,.0f} vs parallel DV01 ${summary['portfolio_dv01_usd_per_bp']:,.0f}. Localized triangular bumps peak at the named key and taper linearly to adjacent keys (0Y and 40Y boundary anchors).")
elif page=="Scenario Analysis":
    names=sql("SELECT name FROM scenario_definitions ORDER BY name").name.tolist(); name=st.selectbox("Scenario",names,index=names.index(summary["worst_scenario"]) if summary["worst_scenario"] in names else 0)
    x=sql("SELECT instrument_id,maturity_bucket,pnl,duration_pnl,duration_convexity_pnl FROM scenario_results WHERE curve_date=? AND scenario_name=?",(asof,name)); c1,c2=st.columns(2); c1.metric("Full-repricing P&L",f"${x.pnl.sum():,.0f}"); c2.metric("Capital impact",f"{x.pnl.sum()/summary['portfolio_market_value_usd']:.2%}"); st.plotly_chart(px.bar(x,x="instrument_id",y="pnl",color="maturity_bucket"),use_container_width=True); st.dataframe(x,width="stretch",hide_index=True)
elif page=="P&L Attribution":
    a=sql("SELECT curve_date,SUM(actual_pnl) actual_pnl,SUM(carry) carry,SUM(rolldown) rolldown,SUM(curve_movement) curve_movement,SUM(nonlinear) nonlinear,SUM(residual) residual FROM pnl_attribution GROUP BY curve_date ORDER BY curve_date"); comp=a.melt(id_vars="curve_date",value_vars=["carry","rolldown","curve_movement","nonlinear","residual"],var_name="component",value_name="pnl")
    st.plotly_chart(px.bar(comp,x="curve_date",y="pnl",color="component",title="Daily attribution reconciliation"),use_container_width=True); cum=comp.groupby("component",as_index=False).pnl.sum(); st.plotly_chart(px.bar(cum,x="component",y="pnl",title="Cumulative attribution"),use_container_width=True); st.caption("Order: prior valuation → carry → rolldown on frozen prior curve → first-order curve move → exact nonlinear remainder → numerical residual. Tolerance: $0.01 per instrument/day.")
elif page=="Model Validation":
    x=sql("SELECT test_name,primary_value,challenger_value,difference,status,details FROM model_validation_results WHERE curve_date=?",(asof,)); st.dataframe(x,width="stretch",hide_index=True)
    s=sql("SELECT scenario_name,SUM(pnl) full_pnl,SUM(duration_pnl) duration,SUM(duration_convexity_pnl) duration_convexity FROM scenario_results WHERE curve_date=? GROUP BY scenario_name",(asof,)); s["duration_error"]=s.duration-s.full_pnl; s["duration_convexity_error"]=s.duration_convexity-s.full_pnl; st.plotly_chart(px.scatter(s,x="full_pnl",y="duration_error",hover_name="scenario_name",title="Approximation error vs full-repricing P&L"),use_container_width=True); st.dataframe(s,width="stretch",hide_index=True)
elif page=="Limits and Breaches":
    l=sql("SELECT metric,operator,limit_value,severity,description FROM risk_limits ORDER BY metric"); b=sql("SELECT observed_timestamp,metric,observed_value,limit_value,severity,status,description FROM limit_breaches ORDER BY observed_timestamp DESC"); st.success("No open breaches" if b.empty else f"{len(b)} breach(es) detected")
    st.subheader("Configured demonstrative limits"); lf=l.copy(); lf["limit_value"]=lf["limit_value"].map(lambda value:f"{value:,.4f}".rstrip("0").rstrip(".")); st.table(lf)
    st.subheader("Detected breaches")
    if b.empty: st.caption("No persisted breaches for the current as-of date.")
    else:
        bf=b.copy(); bf["observed_value"]=bf["observed_value"].map(lambda value:f"{value:,.4f}"); bf["limit_value"]=bf["limit_value"].map(lambda value:f"{value:,.4f}"); st.table(bf)
else:
    h=sql("SELECT mode,hedge_instrument,quantity,market_value,pre_risk,post_risk,residual_json FROM hedge_results WHERE curve_date=?",(asof,)); mode=st.selectbox("Hedge mode",["parallel_dv01","key_rate"]); x=h[h["mode"]==mode]
    display=x[["hedge_instrument","quantity","market_value","pre_risk","post_risk"]].copy(); display.columns=["Instrument","Quantity","Market value (USD)","Risk before","Risk after"]; display["Quantity"]=display["Quantity"].map(lambda value:f"{value:,.2f}"); display["Market value (USD)"]=display["Market value (USD)"].map(lambda value:f"${value:,.0f}"); display["Risk before"]=display["Risk before"].map(lambda value:f"{value:,.2f}"); display["Risk after"]=display["Risk after"].map(lambda value:f"{value:,.2f}"); st.table(display)
    pre=float(x.pre_risk.iloc[0]); post=float(x.post_risk.iloc[0]); hd=summary["parallel_hedge"] if mode=="parallel_dv01" else summary["key_rate_hedge"]; c1,c2,c3=st.columns(3); c1.metric("Hedge market value",f"${hd['market_value']:,.0f}"); c2.metric("Worst stress before",f"${hd['stress_before']:,.0f}"); c3.metric("Same stress after",f"${hd['stress_after']:,.0f}"); st.plotly_chart(px.bar(x=["Before","After"],y=[pre,post],labels={"x":"","y":"Target risk (USD/bp or vector norm)"}),use_container_width=True); st.warning("Hedges are illustrative, can require short positions, and do not eliminate basis, liquidity, financing or unhedged-bucket risk.")
