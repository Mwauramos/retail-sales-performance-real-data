"""Additional extract-level analytics. Percentages use a 0–100 scale."""
import numpy as np
import pandas as pd

EXCLUSIONS = {
    "POST": "postage", "DOT": "postage", "C2": "carriage", "23444": "carriage",
    "23574": "packing service", "M": "manual", "D": "discount", "S": "samples",
    "BANK CHARGES": "bank charges", "AMAZONFEE": "marketplace fee",
    "B": "bad debt", "CRUK": "commission", "22016": "voucher",
}
# Explicit source keys for the investigated event, never a blanket SKU exclusion.
EVENT = ("581483", "C581484")


def classify(code, has_name=True):
    if code.startswith("GIFT_0001_"):
        return "voucher"
    return EXCLUSIONS.get(code, "merchandise" if has_name else "unverified")


def score(customers, legacy=False):
    c = customers.copy()
    for field, name in [("recency_days", "r_score"), ("frequency", "f_score"), ("monetary_gbp", "m_score")]:
        values = c[field]
        if legacy:
            bands = pd.qcut(values.rank(method="first"), 4, labels=False).astype(int)
            c[name] = 4 - bands if name == "r_score" else bands + 1
        else:
            if name == "m_score":
                values = values.round(3)
            # Fraction strictly below + half the tied mass. Lower recency is better.
            pct = (values.rank(method="average", ascending=name != "r_score") - .5) / len(c)
            c[name] = np.ceil(pct * 4).astype(int)
    recent = c.r_score >= 3
    frequent = c.f_score >= 3
    c["rfm_segment"] = np.select(
        [recent & frequent, frequent, recent, c.f_score == 1],
        ["Champions", "At risk", "Recent customers", "Occasional customers"],
        default="Established customers")
    return c


def segment_totals(c):
    return c.groupby("rfm_segment").agg(customers=("customer_id", "size"),
                                         sales_gbp=("monetary_gbp", "sum"))


def retention(ids, end):
    months = ids.invoice_date.dt.to_period("M")
    activity = pd.DataFrame({"customer_id": ids.customer_id, "period": months}).drop_duplicates()
    activity["cohort"] = activity.groupby("customer_id").period.transform("min")
    activity["age"] = activity.period.astype(int) - activity.cohort.astype(int)
    counts = activity.groupby(["cohort", "age"]).size()
    sizes = activity.groupby("cohort").customer_id.nunique()
    last = end.to_period("M")
    grid = pd.MultiIndex.from_product([sizes.index, range(last.ordinal - sizes.index.min().ordinal + 1)],
                                      names=["cohort", "age"])
    cells = counts.reindex(grid, fill_value=0).rename("customers").reset_index()
    cells["cohort_size"] = cells.cohort.map(sizes)
    obs = pd.PeriodIndex([m + int(i) for m, i in zip(cells.cohort, cells.age)], freq="M")
    cells["observation_month"] = obs.to_timestamp()
    cells["status"] = np.select([obs > last, (obs == last) & (end.day < last.days_in_month)],
                                ["future", "partial"], default="complete")
    cells["customers"] = cells.customers.astype("Int64").mask(cells.status.eq("future"))
    cells["retention_pct"] = 100 * cells.customers / cells.cohort_size
    cells["cohort_month"] = cells.pop("cohort").dt.to_timestamp()
    cells = cells.rename(columns={"age": "months_since_first_purchase"})
    complete = cells.loc[cells.status.eq("complete")].copy()
    weighted = complete.groupby("months_since_first_purchase", as_index=False).agg(
        eligible_cohorts=("cohort_month", "size"), retained=("customers", "sum"),
        eligible_customers=("cohort_size", "sum"))
    weighted["retention_pct"] = 100 * weighted.retained / weighted.eligible_customers
    return cells, complete, weighted


def coverage(sales, key):
    frame = sales[["customer_id", "invoice_no", "line_value_gbp"]].copy()
    frame["known"] = frame.customer_id.notna()
    frame["identified_gbp"] = frame.line_value_gbp.where(frame.known, 0)
    frame["identified_invoice"] = frame.invoice_no.where(frame.known)
    grouped = frame.groupby(key).agg(sales_gbp=("line_value_gbp", "sum"),
        identified_gbp=("identified_gbp", "sum"), invoices=("invoice_no", "nunique"),
        identified_invoices=("identified_invoice", "nunique"), customers=("customer_id", "nunique"))
    grouped["unidentified_gbp"] = (grouped.sales_gbp - grouped.identified_gbp).round(3)
    grouped["unidentified_invoices"] = grouped.invoices - grouped.identified_invoices
    grouped["missing_sales_pct"] = 100 * grouped.unidentified_gbp / grouped.sales_gbp
    grouped["invoice_coverage_pct"] = 100 * grouped.identified_invoices / grouped.invoices
    return grouped.reset_index()


def rank(values):
    # Input index is sorted by stock code for deterministic ties.
    return values.round(3).rank(method="first", ascending=False).astype("Int64")


def products(frame, sales, product, raw_sales):
    all_codes = frame.groupby("stock_code").line_value_gbp.sum().round(3).rename("signed_gbp").to_frame()
    names = product.set_index("stock_code").description
    all_codes["description"] = names.reindex(all_codes.index)
    all_codes["category"] = [classify(k, pd.notna(v)) for k, v in all_codes.description.items()]
    all_codes["eligible"] = all_codes.category.eq("merchandise")
    all_codes["positive_gbp"] = product.set_index("stock_code").sales_revenue_gbp.reindex(all_codes.index, fill_value=0)
    pr = all_codes.loc[all_codes.positive_gbp.gt(0)].copy()
    pr["overall_rank"] = rank(pr.positive_gbp)
    pr["raw_positive_gbp"] = raw_sales.groupby("stock_code").line_value_gbp.sum().round(3)
    pr["raw_rank"] = rank(pr.raw_positive_gbp)
    pr["sales_delta_gbp"] = (pr.positive_gbp - pr.raw_positive_gbp).round(3)
    pr["sales_delta_pct"] = 100 * pr.sales_delta_gbp / pr.raw_positive_gbp
    pr["merchandise_rank"] = rank(pr.positive_gbp.where(pr.eligible))
    event = sales.loc[sales.invoice_no.eq(EVENT[0])].groupby("stock_code").line_value_gbp.sum()
    pr["sensitivity_gbp"] = pr.positive_gbp.sub(event, fill_value=0).round(3)
    pr["sensitivity_rank"] = rank(pr.sensitivity_gbp.where(pr.eligible & pr.sensitivity_gbp.gt(0)))
    pr["signed_merchandise_rank"] = rank(pr.signed_gbp.where(pr.eligible))
    return all_codes.reset_index(), pr.sort_values("overall_rank").reset_index()


def temporal(out, sales, end):
    invoice = out["invoice_summary"]
    daily = out["daily_sales"]
    weekday = out["weekday_sales"].copy()
    daily_stats = daily.groupby(daily.date.dt.day_name()).sales_revenue_gbp.agg(
        observed_dates="size", mean_daily_gbp="mean", median_daily_gbp="median")
    weekday = weekday.join(daily_stats, on="weekday")
    weekday["units_sold"] = weekday.weekday.map(invoice.groupby("weekday").units.sum()).astype(int)
    weekday["weekday_order"] = weekday.weekday.map(dict(zip("Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split(), range(1, 8)))).astype(int)
    hour = out["hourly_sales"].copy()
    hour["line_time_gbp"] = hour.hour.map(sales.groupby("invoice_hour").line_value_gbp.sum())
    hour["without_event_gbp"] = hour.hour.map(invoice.loc[invoice.invoice_no.ne(EVENT[0])].groupby("hour").revenue_gbp.sum()).fillna(0)
    top = invoice.nlargest(10, "revenue_gbp")
    hour["without_top10_gbp"] = hour.hour.map(invoice.drop(top.index).groupby("hour").revenue_gbp.sum()).fillna(0)
    hour["units_sold"] = hour.hour.map(invoice.groupby("hour").units.sum())
    month = out["monthly_sales"].copy()
    month["status"] = np.where(month.month + pd.offsets.MonthEnd(0) > end.normalize(), "partial", "complete")
    month.loc[month.status.eq("partial"), "month_over_month_pct"] = np.nan
    periods = []
    for months_back in [1, 0]:
        cutoff = end - pd.DateOffset(months=months_back)
        start = cutoff.normalize().replace(day=1)
        for basis, until in [("calendar", cutoff.normalize() + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)),
                             ("clock", cutoff)]:
            subset = invoice.loc[invoice.invoice_date.between(start, until)]
            periods.append(dict(month=start, basis=basis, through=min(until, end),
                positive_gbp=subset.revenue_gbp.sum(),
                without_event_gbp=subset.loc[subset.invoice_no.ne(EVENT[0]), "revenue_gbp"].sum()))
    comparison = pd.DataFrame(periods)
    for field in ["positive", "without_event"]:
        comparison[field + "_growth_pct"] = comparison.groupby("basis")[field + "_gbp"].pct_change() * 100
    return dict(weekday_analysis=weekday, hourly_analysis=hour, monthly_periods=month,
                matched_periods=comparison)


def differences(raw, clean):
    table = pd.DataFrame({"before": raw, "after": clean})
    table["delta"] = (table.after - table.before).round(3)
    table["absolute_difference"] = table.delta.abs()
    table["change_pct"] = 100 * table.delta / table.before.abs().replace(0, np.nan)
    return table.rename_axis("metric").reset_index()


def snapshot(frame, sales, customers):
    return dict(rows=len(frame), positive_gbp=sales.line_value_gbp.sum(),
                signed_gbp=frame.line_value_gbp.sum(), units=sales.quantity.sum(),
                invoices=sales.invoice_no.nunique(), identified=sales.customer_id.nunique(),
                all_known_customers=frame.customer_id.nunique(),
                cancellation_gbp=frame.loc[frame.transaction_type.eq("cancellation"), "line_value_gbp"].sum(),
                **{"rf_" + k: v for k, v in customers.rfm_segment.value_counts().items()})


def analyse(frame, raw, out):
    sales = out["sales_lines"]
    raw_sales = raw.loc[raw.transaction_type.eq("sale")]
    c = out["customer_summary"]
    legacy = score(c, legacy=True)
    before = c.copy()
    before["monetary_gbp"] = before.customer_id.map(raw_sales.groupby("customer_id").line_value_gbp.sum())
    before = score(before)
    out["segment_summary"] = segment_totals(c).join(segment_totals(legacy).add_prefix("legacy_")).reset_index()
    out["duplicate_sensitivity"] = differences(snapshot(raw, raw_sales, before), snapshot(frame, sales, c))
    out["product_eligibility"], out["product_rankings"] = products(frame, sales, out["product_summary"], raw_sales)
    out["coverage_country"] = coverage(sales, sales.country)
    out["coverage_month"] = coverage(sales, sales.invoice_month.rename("month"))
    out["coverage_month"]["month"] = pd.to_datetime(out["coverage_month"].month, format="%Y-%m")
    end = frame.invoice_date.max()
    cells, complete, weighted = retention(sales.dropna(subset=["customer_id"]), end)
    out.update(cohort_observations=cells, cohort_completed=complete, retention_weighted=weighted)
    out.update(temporal(out, sales, end))
    out["exceptional_transactions"] = frame.loc[frame.invoice_no.isin(EVENT), [
        "invoice_no", "stock_code", "invoice_date", "quantity", "unit_price", "line_value_gbp", "transaction_type"]]
    return dict(segment_changes=int((legacy.rfm_segment != c.rfm_segment).sum()),
                duplicate_rf_changes=int((before.rfm_segment != c.rfm_segment).sum()),
                duplicate_m_changes=int((before.m_score != c.m_score).sum()),
                multiple_timestamps=int((sales.groupby("invoice_no").invoice_date.nunique() > 1).sum()),
                multiple_hours=int((sales.groupby("invoice_no").invoice_hour.nunique() > 1).sum()))


def validate(out, db_path):
    import sqlite3
    c = out["customer_summary"]
    obs = out["cohort_observations"]
    year = obs.cohort_month.dt.strftime("%Y-%m")
    actual = {(m, age): int(n) for m, age, n in zip(year, obs.months_since_first_purchase,
              obs.customers) if pd.notna(n) and n}
    with sqlite3.connect(db_path) as db:
        expected = {(m, age): n for m, age, n in db.execute(
            "SELECT cohort,age,count(*) FROM vw_customer_months GROUP BY cohort,age")}
        weighted = db.execute("SELECT retention_pct FROM vw_weighted_retention ORDER BY months_since_first_purchase").fetchall()
        merch = db.execute("SELECT sum(line_value_gbp) FROM vw_merchandise").fetchone()[0]
        known = db.execute("SELECT sum(line_value_gbp) FROM vw_positive_sales_lines WHERE customer_id IS NOT NULL").fetchone()[0]
    sales = out["sales_lines"]
    pr = out["product_rankings"]
    checks = {
        "rf_exclusive": c.customer_id.is_unique and c.rfm_segment.notna().all() and len(c) == sales.customer_id.nunique(),
        "rf_totals": abs(out["segment_summary"].sales_gbp.sum() - known) < .0005,
        "scores_preserve_ties": all(c.groupby(f)[k].nunique().max() == 1 for f,k in [
            ("frequency", "f_score"), ("recency_days", "r_score"), ("monetary_gbp", "m_score")]),
        "merchandise_sql": abs(pr.loc[pr.eligible, "positive_gbp"].sum() - merch) < .0005,
        "cohort_customer_months": actual == expected,
        "cohort_initial": obs.loc[obs.months_since_first_purchase.eq(0), "customers"].sum() == len(c),
        "cohort_future": obs.retention_pct.isna().equals(obs.status.eq("future")),
        "cohort_bounds": obs.retention_pct.dropna().between(0, 100).all(),
        "weighted_sql": np.allclose(np.array(weighted).ravel(), out["retention_weighted"].retention_pct.to_numpy(dtype=float)),
        "weekday_dates": out["weekday_analysis"].observed_dates.sum() == len(out["daily_sales"]),
        "hourly_total": abs(out["hourly_analysis"].line_time_gbp.sum() - sales.line_value_gbp.sum()) < .0005,
        "partial_mom_blank": out["monthly_periods"].query("status == 'partial'").month_over_month_pct.isna().all(),
    }
    for key in ["coverage_month", "coverage_country"]:
        a = out[key]
        checks[key] = (abs(a.identified_gbp.sum() - known) < .0005 and
                       abs(a.sales_gbp.sum() - sales.line_value_gbp.sum()) < .0005 and
                       np.allclose(a.identified_gbp + a.unidentified_gbp, a.sales_gbp, atol=.0005, rtol=0)
                       and a.invoices.sum() == sales.invoice_no.nunique())
    if not all(checks.values()):
        raise AssertionError([k for k, v in checks.items() if not v])
    return {k: bool(v) for k,v in checks.items()}


def narrative(out):
    segment = out["segment_summary"].set_index("rfm_segment")
    ch = segment.loc["Champions"]
    cov = out["coverage_country"]
    pr = out["product_rankings"]
    weekday = out["weekday_analysis"]
    weighted = out["retention_weighted"].iloc[1]
    comparison = out["matched_periods"].query("basis == 'clock'").iloc[-1]
    dup = out["duplicate_sensitivity"].set_index("metric")
    return f"""## Sensitivity and analytical scope

Merchandise positive sales are £{pr.loc[pr.eligible, 'positive_gbp'].sum():,.2f}. Charges remain in financial totals and all-code ABC. Stock code 23843 remains merchandise. Removing the exceptional sale only for sensitivity changes the matched-cutoff comparison from {comparison.positive_growth_pct:.2f}% to {comparison.without_event_growth_pct:.2f}% (1–9 November versus 1–9 December through 12:50).

{ch.customers:,.0f} RF Champions generated £{ch.sales_gbp:,.2f} of identified sales. Monetary scores are descriptive. £{cov.unidentified_gbp.sum():,.2f} of sales lacked customer IDs. Month-one retention across complete observations is {weighted.retention_pct:.2f}% ({weighted.retained:,.0f} of {weighted.eligible_customers:,.0f}). First observed purchase may follow earlier activity outside this extract.

{weekday.loc[weekday.mean_daily_gbp.idxmax(), 'weekday']} leads on sales per observed trading date. Invoice value is assigned to the earliest positive line timestamp. No Saturday transactions were recorded.

Without unique line IDs, duplicate removal is an assumption. Retaining exact repeats gives £{dup.loc['positive_gbp','before']:,.2f} in positive sales, a difference of £{dup.loc['positive_gbp','absolute_difference']:,.2f}. See the duplicate sensitivity output for signed and customer comparisons.
"""
