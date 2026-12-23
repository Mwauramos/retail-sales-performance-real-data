"""Build the six-page interactive HTML companion from validated summary outputs."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
SUMMARY = ROOT / "outputs" / "summary"
PROCESSED = ROOT / "data" / "processed"
OUT = Path(__file__).resolve().parent / "retail_sales_dashboard.html"


def read_summary(name: str) -> pd.DataFrame:
    return pd.read_csv(SUMMARY / name)


monthly = read_summary("monthly_periods.csv")
products = pd.read_csv(SUMMARY / "product_summary.csv", dtype={"stock_code": "string"})
bridge = read_summary("reconciliation_bridge.csv")
if not products["stock_code"].is_unique:
    raise ValueError("Duplicate product codes")

countries = read_summary("country_summary.csv")
customers = read_summary("customer_summary.csv")
cohorts = read_summary("cohort_completed.csv")
weekdays = read_summary("weekday_analysis.csv")
hours = read_summary("hourly_analysis.csv")
adjustments = pd.read_csv(PROCESSED / "cleaned_transactions.csv", low_memory=False)

monthly["month"] = pd.to_datetime(monthly["month"])
cohorts["cohort_month"] = pd.to_datetime(cohorts["cohort_month"])
adjustments["invoice_month"] = pd.to_datetime(adjustments["invoice_month"])

negative = adjustments[adjustments["transaction_type"] != "sale"].copy()
negative["adjustment_value_gbp"] = pd.to_numeric(negative["line_value_gbp"], errors="coerce").fillna(0)
adjustment_month = (
    negative.groupby(["invoice_month", "transaction_type"], as_index=False)
    .agg(adjustment_value_gbp=("adjustment_value_gbp", "sum"), lines=("invoice_no", "size"), invoices=("invoice_no", "nunique"))
)
adjustment_products = (
    negative.groupby("description", as_index=False)
    .agg(adjustment_value_gbp=("adjustment_value_gbp", "sum"), lines=("invoice_no", "size"), invoices=("invoice_no", "nunique"))
    .sort_values("adjustment_value_gbp")
    .head(12)
)
adjustment_kinds = (
    negative.groupby("transaction_type", as_index=False)
    .agg(adjustment_value_gbp=("adjustment_value_gbp", "sum"), lines=("invoice_no", "size"), invoices=("invoice_no", "nunique"))
)

positive_sales = monthly["sales_revenue_gbp"].sum()
positive_invoices = int(monthly["invoices"].sum())
identified_customers = int(customers["customer_id"].nunique())
repeat_share = float(customers["repeat_customer"].astype(str).str.lower().isin(["true", "1"]).mean() * 100)
avg_invoice = float(positive_sales / positive_invoices)
date_start = monthly["month"].min().strftime("%b %Y")
date_end = monthly["month"].max().strftime("%b %Y")

ranks = read_summary("product_rankings.csv")
segments = read_summary("segment_summary.csv")
coverage = read_summary("coverage_country.csv")
weighted = read_summary("retention_weighted.csv")
merch = ranks.loc[ranks.eligible].sort_values("merchandise_rank")
cancel_gbp = bridge.loc[bridge.transaction_type.eq("cancellation"), "signed_value_gbp"].sum()
summary_text = {
    "scope": f"Merchandise sales £{merch.positive_gbp.sum():,.2f}. Top five by positive sales: " +
             ", ".join(merch.head(5).description) +
             ". Stock code 23843 remains merchandise. Excluding its exceptional invoice is a separate sensitivity test.",
    "coverage": f"Missing IDs account for {coverage.unidentified_gbp.sum()/positive_sales:.2%} of positive sales. "
                f"Month-one retention across completed periods: {weighted.iloc[1].retention_pct:.2f}% (weighted by eligible cohort size).",
    "timing": f"{weekdays.loc[weekdays.mean_daily_gbp.idxmax(), 'weekday']} leads per observed trading date. "
              "No Saturday activity is recorded. Times use the earliest positive invoice line. December 2011 is partial.",
    "ratio": f"Cancellation value ratio: {abs(cancel_gbp)/positive_sales:.2%} of positive sales. Other signed entries are separate.",
}
payload = {
    "bridge": bridge.to_dict(orient="records"),
    "signed_total": round(float(bridge["signed_value_gbp"].sum()), 3),
    "monthly": monthly.to_dict(orient="records"),
    "products": products.to_dict(orient="records"),
    "countries": countries.to_dict(orient="records"),
    "segments": segments[["rfm_segment","customers","sales_gbp"]].to_dict(orient="records"),
    "cohorts": cohorts.to_dict(orient="records"),
    "weekdays": weekdays.to_dict(orient="records"),
    "hours": hours.to_dict(orient="records"),
    "adjustment_month": adjustment_month.to_dict(orient="records"),
    "adjustment_products": adjustment_products.to_dict(orient="records"),
    "adjustment_kinds": adjustment_kinds.to_dict(orient="records"),
}
# Convert missing values (for example first-month growth) to JSON null.
for key, records in payload.items():
    if isinstance(records, list):
        for record in records:
            for field, value in record.items():
                if pd.isna(value):
                    record[field] = None
payload_json = json.dumps(payload, allow_nan=False, default=str, separators=(",", ":")).replace("</", "<\\/")

html = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Retail Sales Performance | Interactive Analysis</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
:root{--bg:#f3f6fb;--ink:#162338;--muted:#66768c;--line:#e3eaf3;--blue:#2864dc;--teal:#10a6a0;--orange:#ec8a42;--red:#d85652;--card:#fff;--nav:#10213b}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 Inter,Segoe UI,Arial,sans-serif}header{background:linear-gradient(115deg,#10213b,#214c83);color:white;padding:25px max(28px,calc((100vw - 1380px)/2)) 22px}header .eyebrow{font-size:12px;letter-spacing:.13em;text-transform:uppercase;color:#b8d2ff;font-weight:700}h1{font-size:29px;margin:5px 0 3px;line-height:1.2}header p{margin:0;color:#d5e2f5}.wrap{max-width:1380px;margin:auto;padding:20px 28px 44px}.nav{display:flex;gap:7px;flex-wrap:wrap;margin-bottom:16px}.nav button{background:#e7edf6;border:1px solid #d5dfed;border-radius:9px;color:#34445b;padding:9px 13px;font-weight:650;cursor:pointer}.nav button.active{background:var(--nav);color:#fff;border-color:var(--nav)}.page{display:none}.page.active{display:block}.page-head{display:flex;align-items:end;justify-content:space-between;gap:20px;margin:13px 0 15px}.page-head h2{font-size:23px;margin:0}.page-head p{margin:3px 0 0;color:var(--muted)}.period{font-size:12px;color:var(--muted);white-space:nowrap}.grid{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:15px}.card{background:var(--card);border:1px solid var(--line);border-radius:14px;box-shadow:0 5px 18px #213d5c0b;padding:15px 17px;min-width:0}.kpi{grid-column:span 3;padding:17px 19px}.kpi-label{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.06em;font-weight:700}.kpi-value{font-size:26px;font-weight:750;letter-spacing:-.02em;margin-top:4px}.kpi-note{font-size:12px;color:var(--muted);margin-top:2px}.span-12{grid-column:span 12}.span-8{grid-column:span 8}.span-7{grid-column:span 7}.span-6{grid-column:span 6}.span-5{grid-column:span 5}.span-4{grid-column:span 4}.chart{height:345px}.chart.tall{height:450px}.chart.short{height:285px}.card h3{font-size:15px;margin:0 0 2px}.sub{font-size:12px;color:var(--muted);margin:0 0 8px}.callout{border-left:4px solid var(--teal);background:#edf9f8;padding:11px 14px;border-radius:4px 9px 9px 4px;color:#34535a;font-size:13px}.callout.warn{border-color:var(--orange);background:#fff6ed}.foot{font-size:11px;color:var(--muted);margin-top:13px}.table-wrap{overflow:auto;max-height:410px}table{border-collapse:collapse;width:100%;font-size:12px}th,td{padding:8px 9px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}th{position:sticky;top:0;background:#f7f9fc;color:#53657a}.pill{display:inline-block;padding:2px 8px;border-radius:20px;background:#eaf1ff;color:#2858a6;font-size:11px;font-weight:700}.pill.A{background:#e8f6f2;color:#167b69}.pill.B{background:#fff4e8;color:#ab661b}.pill.C{background:#f1f3f6;color:#586779}.legend{display:flex;gap:14px;font-size:12px;color:var(--muted)}.swatch{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:5px}.filters{display:flex;gap:10px;align-items:center}.filters label{font-size:12px;color:var(--muted)}select{padding:7px 10px;border:1px solid var(--line);border-radius:8px;background:white;color:var(--ink)}@media(max-width:850px){.kpi{grid-column:span 6}.span-8,.span-7,.span-6,.span-5,.span-4{grid-column:span 12}.page-head{display:block}.period{margin-top:6px}.chart{height:310px}}@media(max-width:520px){.wrap{padding:14px}.kpi{grid-column:span 12}h1{font-size:24px}}
</style></head><body>
<header><div class="eyebrow">Retail sales performance</div><h1>From transaction history to commercial decisions</h1><p>Sales, product concentration, customer value, geography, and transaction adjustments · ''' + date_start + r''' to ''' + date_end + r'''</p></header>
<main class="wrap"><nav class="nav" aria-label="Dashboard pages"><button class="active" data-page="overview">Executive overview</button><button data-page="sales">Sales patterns</button><button data-page="products">Product performance</button><button data-page="customers">Customer analytics</button><button data-page="geography">Geographic performance</button><button data-page="adjustments">Returns &amp; cancellations</button></nav>
<section id="overview" class="page active"><div class="page-head"><div><h2>Executive overview</h2><p>Positive sales and transaction context across the observed period.</p></div><div class="period">''' + date_start + r''' to ''' + date_end + r''' · GBP</div></div>
<div class="grid"><div class="card kpi"><div class="kpi-label">Positive sales</div><div class="kpi-value">£''' + f'{positive_sales:,.0f}' + r'''</div><div class="kpi-note">Positive line revenue; excludes negative adjustments</div></div><div class="card kpi"><div class="kpi-label">Positive invoices</div><div class="kpi-value">''' + f'{positive_invoices:,}' + r'''</div><div class="kpi-note">Invoice count summed from monthly summary</div></div><div class="card kpi"><div class="kpi-label">Identified customers</div><div class="kpi-value">''' + f'{identified_customers:,}' + r'''</div><div class="kpi-note">Customers with a recorded customer ID</div></div><div class="card kpi"><div class="kpi-label">Average invoice value</div><div class="kpi-value">£''' + f'{avg_invoice:,.2f}' + r'''</div><div class="kpi-note">Positive sales divided by positive invoices</div></div>
<div class="card span-8"><h3>Monthly positive sales</h3><p class="sub">Positive sales before adjustments. December 2011 ends on 9 December.</p><div id="ov-month" class="chart"></div></div><div class="card span-4"><h3>Leading countries</h3><p class="sub">United Kingdom accounts for the large majority of sales.</p><div id="ov-country" class="chart"></div></div><div class="card span-12"><div class="callout"><b>Reading the numbers:</b> Product sales are positive line values. Cancellations and other negative-quantity transactions are shown separately on the final page. Do not interpret every negative line as a confirmed refund.</div></div></div></section>
<section id="sales" class="page"><div class="page-head"><div><h2>Sales patterns</h2><p>When sales and invoice activity occur, at monthly, weekday, and hour levels.</p></div></div><div class="grid"><div class="card span-8"><h3>Monthly sales and invoice activity</h3><p class="sub">Monthly positive revenue with invoice count in the hover details.</p><div id="sales-month" class="chart"></div></div><div class="card span-4"><h3>Sales by weekday</h3><p class="sub">Positive sales by weekday. Observed trading-day counts differ.</p><div id="sales-weekday" class="chart"></div></div><div class="card span-12"><h3>Sales by invoice hour</h3><p class="sub">Activity is concentrated in the daytime trading window.</p><div id="sales-hour" class="chart short"></div></div></div></section>
<section id="products" class="page"><div class="page-head"><div><h2>Product performance</h2><p>Top products and revenue concentration, with ABC interpreted as contribution rather than profitability.</p></div><div class="filters"><label for="abc-filter">Segment</label><select id="abc-filter"><option value="all">All</option><option>A</option><option>B</option><option>C</option></select></div></div><div class="grid"><div class="card span-7"><h3>Top products by positive sales</h3><p class="sub">Top 15 positive stock codes, including charges and later reversals. Hover for units and invoices.</p><div id="product-top" class="chart tall"></div></div><div class="card span-5"><h3>Revenue concentration by ABC segment</h3><p class="sub">ABC bands summarize cumulative revenue contribution, not margin or profit.</p><div id="product-abc" class="chart"></div></div><div class="card span-12"><h3>Product detail</h3><div id="product-table" class="table-wrap"></div></div></div></section>
<section id="customers" class="page"><div class="page-head"><div><h2>Customer analytics</h2><p>RF segments and completed-month cohort retention; missing IDs are excluded.</p></div></div><div class="grid"><div class="card kpi"><div class="kpi-label">Identified customers</div><div class="kpi-value">''' + f'{identified_customers:,}' + r'''</div><div class="kpi-note">Customer IDs present in the source</div></div><div class="card kpi"><div class="kpi-label">Repeat-customer share</div><div class="kpi-value">''' + f'{repeat_share:.1f}%' + r'''</div><div class="kpi-note">Among identified customers</div></div><div class="card kpi"><div class="kpi-label">Average customer sales</div><div class="kpi-value" id="cust-avg">—</div><div class="kpi-note">Mean monetary value per identified customer</div></div><div class="card kpi"><div class="kpi-label">Segment basis</div><div class="kpi-value">RF</div><div class="kpi-note">Monetary score is descriptive only</div></div><div class="card span-5"><h3>RF segment sizes</h3><p class="sub">Identified customers by recency and frequency.</p><div id="customer-rfm" class="chart"></div></div><div class="card span-7"><h3>Cohort retention</h3><p class="sub">Percent of each cohort active by months since first observed purchase. Later cohorts are right-censored.</p><div id="customer-cohort" class="chart tall"></div></div><div class="card span-12"><div class="callout warn">Cohort rows without an observed follow-up month are not zero retention. They are not yet observable in this dataset window.</div></div></div></section>
<section id="geography" class="page"><div class="page-head"><div><h2>Geographic performance</h2><p>Ranked country comparison across revenue, invoice volume, and identified customer counts.</p></div><div class="filters"><label for="geo-metric">Metric</label><select id="geo-metric"><option value="sales_revenue_gbp">Positive sales (£)</option><option value="invoices">Invoices</option><option value="customers">Identified customers</option></select></div></div><div class="grid"><div class="card span-8"><h3 id="geo-title">Positive sales by country</h3><p class="sub">Ranked bars are used as the primary view to avoid ambiguous map geocoding.</p><div id="geo-chart" class="chart tall"></div></div><div class="card span-4"><h3>Country detail</h3><div id="geo-table" class="table-wrap"></div></div></div></section>
<section id="adjustments" class="page"><div class="page-head"><div><h2>Returns and cancellations</h2><p>Signed non-sale transaction lines reported separately from positive sales.</p></div></div><div class="grid"><div class="card kpi"><div class="kpi-label">Cancellation value</div><div class="kpi-value" id="adj-cancel">—</div><div class="kpi-note">Signed transaction lines</div></div><div class="card kpi"><div class="kpi-label">Cancellation invoices</div><div class="kpi-value" id="adj-invoices">—</div><div class="kpi-note">Distinct invoice count</div></div><div class="card kpi"><div class="kpi-label">Other adjustment lines</div><div class="kpi-value" id="adj-other-lines">—</div><div class="kpi-note">Other negative-quantity entries</div></div><div class="card kpi"><div class="kpi-label">Other adjustment value</div><div class="kpi-value" id="adj-other-value">—</div><div class="kpi-note">Signed values; not confirmed refunds</div></div><div class="card span-12"><h3>All cleaned transactions</h3><div id="signed-bridge"></div><p class="sub">Other entries include negative prices. Invoice counts can overlap. Signed amounts do not establish cash refunds or accounting revenue.</p></div><div class="card span-7"><h3>Signed cancellation value by month</h3><p class="sub">Negative values reflect transaction records, not verified cash refunds.</p><div id="adj-month" class="chart"></div></div><div class="card span-5"><h3>Descriptions with largest negative value</h3><p class="sub">Top 12 by signed non-sale value.</p><div id="adj-product" class="chart"></div></div><div class="card span-12"><div class="callout warn">The source categorizes cancellation and return or adjustment transactions. The dataset does not prove that every negative line represents a completed customer refund.</div></div></div></section>
<p class="foot">Source: UCI Online Retail transaction data and project-generated summary outputs. Interactive charts use the included project summaries. The HTML companion is descriptive; the six-page Power BI draft uses a separate import snapshot.</p></main>
<script>const D=__DATA__;
const C={blue:'#2864dc',teal:'#10a6a0',orange:'#ec8a42',red:'#d85652',muted:'#66768c',grid:'#e8edf4'};
const layout=(title='')=>({title:{text:title,font:{size:14,color:'#162338'}},paper_bgcolor:'rgba(0,0,0,0)',plot_bgcolor:'rgba(0,0,0,0)',margin:{l:58,r:20,t:28,b:46},font:{family:'Inter,Segoe UI,Arial',size:11,color:C.muted},xaxis:{gridcolor:C.grid,zerolinecolor:C.grid},yaxis:{gridcolor:C.grid,zerolinecolor:C.grid},showlegend:false});
const cfg={responsive:true,displaylogo:false,modeBarButtonsToRemove:['lasso2d','select2d']};
function plot(id,traces,lay={}){Plotly.newPlot(id,traces,{...layout(),...lay},cfg)}
function money(v){return '£'+Number(v).toLocaleString('en-GB',{maximumFractionDigits:0})}
function renderProducts(filter='all'){let rows=D.products.filter(x=>filter==='all'||x.abc_segment===filter).slice(0,15).reverse();plot('product-top',[{type:'bar',orientation:'h',x:rows.map(x=>x.sales_revenue_gbp),y:rows.map(x=>x.stock_code+" "+(x.description||"")),marker:{color:rows.map(x=>x.abc_segment==='A'?C.blue:x.abc_segment==='B'?C.teal:'#9eabc0')},customdata:rows.map(x=>[x.units_sold,x.invoice_count,x.abc_segment]),hovertemplate:'%{y}<br>Sales £%{x:,.0f}<br>Units %{customdata[0]:,}<br>Invoices %{customdata[1]:,}<br>ABC %{customdata[2]}<extra></extra>'}],{margin:{l:190,r:20,t:22,b:42},xaxis:{title:'Positive sales (GBP)',gridcolor:C.grid},yaxis:{automargin:true}});let by={};D.products.forEach(x=>by[x.abc_segment]=(by[x.abc_segment]||0)+x.sales_revenue_gbp);plot('product-abc',[{type:'bar',x:Object.keys(by),y:Object.values(by),marker:{color:[C.blue,C.teal,C.orange]},text:Object.values(by).map(x=>money(x)),textposition:'outside',hovertemplate:'Segment %{x}<br>Revenue £%{y:,.0f}<extra></extra>'}],{yaxis:{title:'Positive sales (GBP)',gridcolor:C.grid}});document.getElementById('product-table').innerHTML='<table><thead><tr><th>Product</th><th>Revenue</th><th>Units</th><th>Invoices</th><th>Share</th><th>ABC</th></tr></thead><tbody>'+rows.slice().reverse().map(x=>`<tr><td>${x.stock_code} ${x.description||""}</td><td>${money(x.sales_revenue_gbp)}</td><td>${Number(x.units_sold).toLocaleString()}</td><td>${Number(x.invoice_count).toLocaleString()}</td><td>${Number(x.revenue_share_pct).toFixed(2)}%</td><td><span class="pill ${x.abc_segment}">${x.abc_segment}</span></td></tr>`).join('')+'</tbody></table>'}
function renderGeo(metric){let rows=D.countries.slice().sort((a,b)=>b[metric]-a[metric]).slice(0,20).reverse();let label=metric==='sales_revenue_gbp'?'Positive sales (GBP)':metric==='invoices'?'Invoices':'Identified customers';document.getElementById('geo-title').textContent=label+' by country';plot('geo-chart',[{type:'bar',orientation:'h',x:rows.map(x=>x[metric]),y:rows.map(x=>x.country),marker:{color:C.blue},customdata:rows.map(x=>[x.sales_revenue_gbp,x.invoices,x.customers]),hovertemplate:'%{y}<br>'+label+': %{x:,.0f}<br>Sales £%{customdata[0]:,.0f}<br>Invoices %{customdata[1]:,}<br>Identified customers %{customdata[2]:,}<extra></extra>'}],{margin:{l:145,r:20,t:20,b:42},xaxis:{title:label,gridcolor:C.grid},yaxis:{automargin:true}})}
function init(){let m=D.monthly;plot('ov-month',[{type:'scatter',mode:'lines+markers',x:m.map(x=>x.month),y:m.map(x=>x.sales_revenue_gbp),line:{color:C.blue,width:2},marker:{size:4},customdata:m.map(x=>[x.invoices,x.average_invoice_gbp]),hovertemplate:'%{x|%b %Y}<br>Revenue £%{y:,.0f}<br>Invoices %{customdata[0]:,}<br>Average invoice £%{customdata[1]:,.2f}<extra></extra>'}],{yaxis:{title:'Positive sales (GBP)',gridcolor:C.grid},xaxis:{title:'Invoice month',gridcolor:C.grid}});let c=D.countries.slice(0,10).reverse();plot('ov-country',[{type:'bar',orientation:'h',x:c.map(x=>x.sales_revenue_gbp),y:c.map(x=>x.country),marker:{color:C.teal},hovertemplate:'%{y}<br>£%{x:,.0f}<extra></extra>'}],{margin:{l:120,r:18,t:20,b:40},xaxis:{title:'GBP',gridcolor:C.grid},yaxis:{automargin:true}});
plot('sales-month',[{type:'bar',x:m.map(x=>x.month),y:m.map(x=>x.sales_revenue_gbp),name:'Sales',marker:{color:C.blue},customdata:m.map(x=>x.invoices),hovertemplate:'%{x|%b %Y}<br>Sales £%{y:,.0f}<br>Invoices %{customdata:,}<extra></extra>'},{type:'scatter',mode:'lines',x:m.map(x=>x.month),y:m.map(x=>x.invoices),name:'Invoices',yaxis:'y2',line:{color:C.orange,width:2},hovertemplate:'%{x|%b %Y}<br>Invoices %{y:,}<extra></extra>'}],{showlegend:true,legend:{orientation:'h',y:1.12},yaxis:{title:'Positive sales (GBP)',gridcolor:C.grid},yaxis2:{title:'Invoices',overlaying:'y',side:'right',showgrid:false}});plot('sales-weekday',[{type:'bar',x:D.weekdays.map(x=>x.weekday),y:D.weekdays.map(x=>x.sales_revenue_gbp),marker:{color:C.teal},customdata:D.weekdays.map(x=>x.invoices),hovertemplate:'%{x}<br>Sales £%{y:,.0f}<br>Invoices %{customdata:,}<extra></extra>'}],{xaxis:{title:'Weekday',tickangle:-25},yaxis:{title:'Positive sales (GBP)',gridcolor:C.grid}});plot('sales-hour',[{type:'bar',x:D.hours.map(x=>x.hour),y:D.hours.map(x=>x.sales_revenue_gbp),marker:{color:C.blue},customdata:D.hours.map(x=>[x.invoices,x.average_invoice_gbp]),hovertemplate:'%{x}:00<br>Sales £%{y:,.0f}<br>Invoices %{customdata[0]:,}<br>Average invoice £%{customdata[1]:,.0f}<extra></extra>'}],{xaxis:{title:'Invoice hour',dtick:1},yaxis:{title:'Positive sales (GBP)',gridcolor:C.grid}});
renderProducts();let rf=D.segments.map(x=>[x.rfm_segment,x.customers]).sort((a,b)=>b[1]-a[1]);plot('customer-rfm',[{type:'bar',x:rf.map(x=>x[0]),y:rf.map(x=>x[1]),marker:{color:C.blue},hovertemplate:'%{x}<br>%{y:,} customers<extra></extra>'}],{xaxis:{tickangle:-30},yaxis:{title:'Identified customers',gridcolor:C.grid}});document.getElementById('cust-avg').textContent=(D.segments.reduce((s,x)=>s+Number(x.sales_gbp),0)/D.segments.reduce((s,x)=>s+x.customers,0)).toLocaleString('en-GB',{style:'currency',currency:'GBP',minimumFractionDigits:2});let cohortRows=[...new Set(D.cohorts.map(x=>x.cohort_month))].sort();let periods=[...new Set(D.cohorts.map(x=>Number(x.months_since_first_purchase)))].sort((a,b)=>a-b);let z=cohortRows.map(co=>periods.map(p=>{let x=D.cohorts.find(r=>r.cohort_month===co&&Number(r.months_since_first_purchase)===p);return x?Number(x.retention_pct):null}));plot('customer-cohort',[{type:'heatmap',x:periods,y:cohortRows.map(x=>String(x).slice(0,7)),z:z,colorscale:[[0,'#e9eff9'],[.5,'#82a9ec'],[1,'#164ca9']],zmin:0,zmax:100,colorbar:{title:'Retention %'},hovertemplate:'Cohort %{y}<br>Month %{x}<br>Retention %{z:.1f}%<extra></extra>'}],{margin:{l:80,r:45,t:16,b:44},xaxis:{title:'Months since first purchase'},yaxis:{title:'Cohort month',autorange:'reversed'}});
renderGeo('sales_revenue_gbp');document.getElementById('geo-table').innerHTML='<table><thead><tr><th>Country</th><th>Sales</th><th>Invoices</th><th>Customers</th></tr></thead><tbody>'+D.countries.slice(0,25).map(x=>`<tr><td>${x.country}</td><td>${money(x.sales_revenue_gbp)}</td><td>${Number(x.invoices).toLocaleString()}</td><td>${Number(x.customers).toLocaleString()}</td></tr>`).join('')+'</tbody></table>';
const pounds = v => Number(v).toLocaleString('en-GB',{style:'currency',currency:'GBP'});
const labels = {sale:'Positive sales', cancellation:'Cancellations', return_or_adjustment:'Other negative quantities', other:'Other entries'};
document.getElementById('signed-bridge').innerHTML =
  '<table><thead><tr><th>Class</th><th>Lines</th><th>Invoices</th><th>Signed GBP</th></tr></thead><tbody>' +
  D.bridge.map(r=>`<tr><td>${labels[r.transaction_type]}</td><td>${r.lines.toLocaleString('en-GB')}</td><td>${r.invoices.toLocaleString('en-GB')}</td><td>${pounds(r.signed_value_gbp)}</td></tr>`).join('') +
  `</tbody><tfoot><tr><th colspan="3">All-line signed value</th><th>${pounds(D.signed_total)}</th></tr></tfoot></table>`;
let ca=D.adjustment_kinds.find(x=>x.transaction_type==='cancellation')||{};let oa=D.adjustment_kinds.find(x=>x.transaction_type==='return_or_adjustment')||{};document.getElementById('adj-cancel').textContent=pounds(ca.adjustment_value_gbp||0);document.getElementById('adj-invoices').textContent=Number(ca.invoices||0).toLocaleString();document.getElementById('adj-other-lines').textContent=Number(oa.lines||0).toLocaleString();document.getElementById('adj-other-value').textContent=pounds(oa.adjustment_value_gbp||0);let am=D.adjustment_month;plot('adj-month',[{type:'bar',x:am.filter(x=>x.transaction_type==='cancellation').map(x=>x.invoice_month),y:am.filter(x=>x.transaction_type==='cancellation').map(x=>x.adjustment_value_gbp),marker:{color:C.red},hovertemplate:'%{x|%b %Y}<br>Signed cancellation value £%{y:,.0f}<extra></extra>'}],{yaxis:{title:'Signed value (GBP)',gridcolor:C.grid},xaxis:{title:'Invoice month'}});let ap=D.adjustment_products.slice().reverse();plot('adj-product',[{type:'bar',orientation:'h',x:ap.map(x=>x.adjustment_value_gbp),y:ap.map(x=>x.description),marker:{color:C.red},customdata:ap.map(x=>x.lines),hovertemplate:'%{y}<br>Signed value £%{x:,.0f}<br>Lines %{customdata:,}<extra></extra>'}],{margin:{l:180,r:20,t:16,b:45},xaxis:{title:'Signed value (GBP)',gridcolor:C.grid},yaxis:{automargin:true}})}
document.querySelectorAll('.nav button').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.nav button').forEach(x=>x.classList.remove('active'));document.querySelectorAll('.page').forEach(x=>x.classList.remove('active'));b.classList.add('active');document.getElementById(b.dataset.page).classList.add('active');setTimeout(()=>window.dispatchEvent(new Event('resize')),20)}));document.getElementById('abc-filter').addEventListener('change',e=>renderProducts(e.target.value));document.getElementById('geo-metric').addEventListener('change',e=>renderGeo(e.target.value));init();</script></body></html>'''

from html import escape
for page, key in [("products", "scope"), ("customers", "coverage"), ("sales", "timing"), ("adjustments", "ratio")]:
    marker = f'<section id="{page}" class="page">'
    if marker not in html:
        raise ValueError(page)
    html = html.replace(marker, marker + '<div class="callout">' + escape(summary_text[key]) + '</div>')
html = html.replace("__DATA__", payload_json)
OUT.write_text(html, encoding="utf-8")
print(f"Wrote {OUT} ({OUT.stat().st_size:,} bytes)")
print(f"Period: {date_start} to {date_end}; sales £{positive_sales:,.2f}; invoices {positive_invoices:,}; identified customers {identified_customers:,}")
