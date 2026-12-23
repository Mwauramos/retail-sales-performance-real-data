from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import urllib.request
import zipfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

if __package__:
    from . import analytical_consistency as ac
else:
    import analytical_consistency as ac


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
REPORTS_DIR = ROOT / "reports"
VISUALS_DIR = ROOT / "visuals"
SUMMARY_DIR = ROOT / "outputs" / "summary"
ZIP_URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
DOI = "10.24432/C5BW33"
SEED = 2026


def download_source(force: bool = False) -> Path:
    """Download the official UCI archive and extract its workbook."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    workbook = RAW_DIR / "Online Retail.xlsx"
    archive = RAW_DIR / "online-retail.zip"
    if workbook.exists() and not force:
        return workbook
    request = urllib.request.Request(ZIP_URL, headers={"User-Agent": "retail-sales-performance-analysis/1.0"})
    with urllib.request.urlopen(request, timeout=90) as response, archive.open("wb") as target:
        target.write(response.read())
    with zipfile.ZipFile(archive) as zf:
        members = [n for n in zf.namelist() if n.lower().endswith(".xlsx")]
        if len(members) != 1:
            raise ValueError(f"Expected one Excel workbook in UCI archive, found {members}")
        workbook.write_bytes(zf.read(members[0]))
    archive.unlink(missing_ok=True)
    return workbook


def classify_transactions(df: pd.DataFrame) -> pd.Series:
    """Classify source lines without treating all negative quantities as cancellations."""
    invoice = df["invoice_no"].astype("string").str.strip().str.upper()
    quantity = pd.to_numeric(df["quantity"], errors="coerce")
    price = pd.to_numeric(df["unit_price"], errors="coerce")
    result = np.select(
        [invoice.str.startswith("C", na=False), quantity.lt(0), quantity.gt(0) & price.gt(0)],
        ["cancellation", "return_or_adjustment", "sale"],
        default="other",
    )
    return pd.Series(result, index=df.index, dtype="string")


def load_and_clean(workbook: Path, *, include_raw=False):
    raw = pd.read_excel(workbook, engine="openpyxl")
    original_columns = list(raw.columns)
    column_map = {
        "InvoiceNo": "invoice_no", "StockCode": "stock_code", "Description": "description",
        "Quantity": "quantity", "InvoiceDate": "invoice_date", "UnitPrice": "unit_price",
        "CustomerID": "customer_id", "Country": "country",
    }
    raw.columns = [column_map.get(str(c), re.sub(r"(?<!^)(?=[A-Z])", "_", str(c)).lower()) for c in raw.columns]
    required = {"invoice_no", "stock_code", "description", "quantity", "invoice_date", "unit_price", "customer_id", "country"}
    if set(raw.columns) != required:
        raise ValueError(f"Unexpected UCI schema: {raw.columns.tolist()}")

    exact_duplicate_mask = raw.duplicated(keep="first")
    exact_duplicate_rows = int(exact_duplicate_mask.sum())
    cleaned = raw.copy()
    cleaned["invoice_no"] = cleaned["invoice_no"].astype("string").str.strip().str.upper()
    cleaned["stock_code"] = cleaned["stock_code"].astype("string").str.strip().str.upper()
    cleaned["description"] = cleaned["description"].astype("string").str.strip()
    cleaned["country"] = cleaned["country"].astype("string").str.strip()
    cleaned["quantity"] = pd.to_numeric(cleaned["quantity"], errors="coerce")
    cleaned["unit_price"] = pd.to_numeric(cleaned["unit_price"], errors="coerce")
    cleaned["customer_id"] = pd.to_numeric(cleaned["customer_id"], errors="coerce").astype("Int64")
    cleaned["invoice_date"] = pd.to_datetime(cleaned["invoice_date"], errors="coerce", dayfirst=True)
    cleaned["invoice_date_date"] = cleaned["invoice_date"].dt.normalize()
    cleaned["transaction_type"] = classify_transactions(cleaned)
    cleaned["line_value_gbp"] = cleaned["quantity"] * cleaned["unit_price"]
    cleaned["invoice_month"] = cleaned["invoice_date"].dt.to_period("M").astype("string")
    cleaned["invoice_year"] = cleaned["invoice_date"].dt.year.astype("Int64")
    cleaned["invoice_weekday"] = cleaned["invoice_date"].dt.day_name()
    cleaned["invoice_hour"] = cleaned["invoice_date"].dt.hour.astype("Int64")

    source = cleaned
    cleaned = source.loc[~exact_duplicate_mask].copy()
    audit = {
        "source": "UCI Online Retail",
        "doi": DOI,
        "original_columns": original_columns,
        "raw_rows": int(len(raw)),
        "raw_columns": int(len(raw.columns)),
        "exact_duplicate_rows_removed": exact_duplicate_rows,
        "cleaned_rows": int(len(cleaned)),
        "missing_by_column_before_cleaning": {k: int(v) for k, v in raw.isna().sum().items()},
        "missing_by_column_after_cleaning": {k: int(v) for k, v in cleaned.isna().sum().items()},
        "invalid_date_rows": int(cleaned["invoice_date"].isna().sum()),
        "negative_quantity_rows": int(cleaned["quantity"].lt(0).sum()),
        "zero_quantity_rows": int(cleaned["quantity"].eq(0).sum()),
        "zero_price_rows": int(cleaned["unit_price"].eq(0).sum()),
        "negative_price_rows": int(cleaned["unit_price"].lt(0).sum()),
        "cancellation_rows": int(cleaned["transaction_type"].eq("cancellation").sum()),
        "return_or_adjustment_rows": int(cleaned["transaction_type"].eq("return_or_adjustment").sum()),
        "sale_rows": int(cleaned["transaction_type"].eq("sale").sum()),
        "other_rows": int(cleaned["transaction_type"].eq("other").sum()),
        "invoice_date_min": str(cleaned["invoice_date"].min().date()),
        "invoice_date_max": str(cleaned["invoice_date"].max().date()),
        "unique_invoices": int(cleaned["invoice_no"].nunique()),
        "unique_products": int(cleaned["stock_code"].nunique()),
        "unique_customers_nonmissing": int(cleaned["customer_id"].nunique()),
        "countries": int(cleaned["country"].nunique()),
    }
    return (cleaned, audit, source) if include_raw else (cleaned, audit)


def line_mills(frame: pd.DataFrame) -> pd.Series:
    """Use integer thousandths of GBP for the source's three-place prices."""
    scaled = frame["unit_price"] * 1000
    if not np.allclose(scaled, scaled.round(), rtol=0, atol=1e-6):
        raise ValueError("Missing price or precision beyond GBP 0.001")
    return scaled.round().astype("int64") * frame["quantity"].astype("int64")


def product_summary(sales: pd.DataFrame) -> pd.DataFrame:
    """Rank each positive stock code once, including charges and reversals."""
    if sales["stock_code"].isna().any() or sales["stock_code"].eq("").any():
        raise ValueError("Missing stock code")
    rows = sales[["stock_code", "invoice_no", "quantity", "description"]].copy()
    rows["mills"] = line_mills(sales)
    names = (
        rows.loc[rows["description"].fillna("").ne("")]
        .groupby(["stock_code", "description"], as_index=False)["mills"].sum()
        .sort_values(["mills", "description"], ascending=[False, True])
        .drop_duplicates("stock_code")[["stock_code", "description"]]
    )
    result = (
        rows.groupby("stock_code", as_index=False)
        .agg(mills=("mills", "sum"), units_sold=("quantity", "sum"),
             invoice_count=("invoice_no", "nunique"))
        .merge(names, on="stock_code", how="left", validate="one_to_one")
        .sort_values(["mills", "stock_code"], ascending=[False, True], ignore_index=True)
    )
    mills = result.pop("mills")
    total = mills.sum()
    cumulative = mills.cumsum() * 100
    result["sales_revenue_gbp"] = mills / 1000
    result["revenue_share_pct"] = mills * 100 / total
    result["cumulative_revenue_share_pct"] = cumulative / total
    result["abc_segment"] = np.select(
        [cumulative <= 80 * total, cumulative <= 95 * total], ["A", "B"], default="C"
    )
    return result[["stock_code", "description", "sales_revenue_gbp", "units_sold",
                   "invoice_count", "revenue_share_pct", "cumulative_revenue_share_pct", "abc_segment"]]


def signed_bridge(frame: pd.DataFrame) -> pd.DataFrame:
    rows = frame[["transaction_type", "invoice_no"]].copy()
    rows["mills"] = line_mills(frame)
    rows["negative_price"] = frame["unit_price"].lt(0)
    rows["zero_price"] = frame["unit_price"].eq(0)
    bridge = rows.groupby("transaction_type", as_index=False, dropna=False).agg(
        lines=("invoice_no", "size"), invoices=("invoice_no", "nunique"),
        negative_price_lines=("negative_price", "sum"), zero_price_lines=("zero_price", "sum"),
        mills=("mills", "sum"),
    )
    bridge["signed_value_gbp"] = bridge.pop("mills") / 1000
    return bridge


def aggregate_outputs(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    sales = df.loc[df["transaction_type"].eq("sale")].copy()
    adjustments = df.loc[df["transaction_type"].isin(["cancellation", "return_or_adjustment"])].copy()
    sales["month"] = sales["invoice_date"].dt.to_period("M").dt.to_timestamp()
    sales["weekday"] = sales["invoice_date"].dt.day_name()
    sales["hour"] = sales["invoice_date"].dt.hour

    invoice = sales.groupby("invoice_no", as_index=False).agg(
        invoice_date=("invoice_date", "min"),
        customer_id=("customer_id", "first"),
        country=("country", "first"),
        revenue_gbp=("line_value_gbp", "sum"),
        line_count=("stock_code", "size"),
        units=("quantity", "sum"),
    )
    invoice["month"] = invoice["invoice_date"].dt.to_period("M").dt.to_timestamp()
    invoice["weekday"] = invoice["invoice_date"].dt.day_name()
    invoice["hour"] = invoice["invoice_date"].dt.hour

    monthly = invoice.groupby("month", as_index=False).agg(
        sales_revenue_gbp=("revenue_gbp", "sum"),
        invoices=("invoice_no", "nunique"),
        customers=("customer_id", "nunique"),
        average_invoice_gbp=("revenue_gbp", "mean"),
    )
    monthly["month_label"] = monthly["month"].dt.strftime("%Y-%m")
    monthly["month_over_month_pct"] = monthly["sales_revenue_gbp"].pct_change() * 100

    product = product_summary(sales)
    dim_products = product[["stock_code", "description"]].copy()

    country = sales.groupby("country", as_index=False).agg(
        sales_revenue_gbp=("line_value_gbp", "sum"),
        invoices=("invoice_no", "nunique"),
        customers=("customer_id", "nunique"),
        units_sold=("quantity", "sum"),
    ).sort_values("sales_revenue_gbp", ascending=False)
    country["revenue_share_pct"] = country["sales_revenue_gbp"] / country["sales_revenue_gbp"].sum() * 100
    country["average_invoice_gbp"] = country["sales_revenue_gbp"] / country["invoices"]
    dim_countries = country[["country"]].drop_duplicates().reset_index(drop=True)

    customer_sales = sales.dropna(subset=["customer_id"]).copy()
    snapshot_date = sales["invoice_date"].max().normalize() + pd.Timedelta(days=1)
    customers = customer_sales.groupby("customer_id", as_index=False).agg(
        first_purchase=("invoice_date", "min"), last_purchase=("invoice_date", "max"),
        frequency=("invoice_no", "nunique"), monetary_gbp=("line_value_gbp", "sum"),
        units=("quantity", "sum"),
    )
    customers["recency_days"] = (snapshot_date - customers["last_purchase"].dt.normalize()).dt.days
    customers["cohort_month"] = customers["first_purchase"].dt.to_period("M").dt.to_timestamp()
    customers = ac.score(customers)
    customers["repeat_customer"] = customers["frequency"].gt(1)
    customers["snapshot_date"] = snapshot_date
    dim_customers = customers[["customer_id", "first_purchase", "last_purchase"]].copy()

    cohort = customer_sales.copy()
    first_month = cohort.groupby("customer_id")["invoice_date"].min().dt.to_period("M").dt.to_timestamp()
    cohort["cohort_month"] = cohort["customer_id"].map(first_month)
    cohort["purchase_month"] = cohort["invoice_date"].dt.to_period("M").dt.to_timestamp()
    cohort["months_since_first_purchase"] = (
        (cohort["purchase_month"].dt.year - cohort["cohort_month"].dt.year) * 12
        + cohort["purchase_month"].dt.month - cohort["cohort_month"].dt.month
    )
    cohort_counts = cohort.groupby(["cohort_month", "months_since_first_purchase"])["customer_id"].nunique().reset_index(name="customers")
    cohort_size = cohort_counts.loc[cohort_counts["months_since_first_purchase"].eq(0), ["cohort_month", "customers"]].rename(columns={"customers": "cohort_size"})
    cohort_counts = cohort_counts.merge(cohort_size, on="cohort_month", how="left")
    cohort_counts["retention_pct"] = cohort_counts["customers"] / cohort_counts["cohort_size"] * 100

    daily = invoice.groupby(invoice["invoice_date"].dt.floor("D"), as_index=False).agg(
        sales_revenue_gbp=("revenue_gbp", "sum"), invoices=("invoice_no", "nunique"),
    ).rename(columns={"invoice_date": "date"})
    weekday_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    weekday = invoice.groupby("weekday", as_index=False).agg(
        sales_revenue_gbp=("revenue_gbp", "sum"), invoices=("invoice_no", "nunique"),
        average_invoice_gbp=("revenue_gbp", "mean"),
    )
    weekday["weekday"] = pd.Categorical(weekday["weekday"], categories=weekday_order, ordered=True)
    weekday = weekday.sort_values("weekday")
    hour = invoice.groupby("hour", as_index=False).agg(
        sales_revenue_gbp=("revenue_gbp", "sum"), invoices=("invoice_no", "nunique"),
        average_invoice_gbp=("revenue_gbp", "mean"),
    )

    adjustments_summary = adjustments.groupby("transaction_type", as_index=False).agg(
        adjustment_value_gbp=("line_value_gbp", "sum"),
        lines=("invoice_no", "size"), invoices=("invoice_no", "nunique"),
    )
    cancellation_invoice = adjustments.loc[adjustments["transaction_type"].eq("cancellation")]
    return_adjustments = adjustments.loc[adjustments["transaction_type"].eq("return_or_adjustment")]
    quality = pd.DataFrame([
        ("UCI source lines", len(df)),
        ("Positive sale lines", len(sales)),
        ("Exact duplicate rows removed", int(df.attrs.get("exact_duplicate_rows_removed", 0))),
        ("Cancellation lines", int(df["transaction_type"].eq("cancellation").sum())),
        ("Return or adjustment lines", len(return_adjustments)),
        ("Lines missing customer ID", int(df["customer_id"].isna().sum())),
    ], columns=["metric", "value"])

    # Daily-date dimension for Power BI. Date range follows source records.
    dates = pd.date_range(df["invoice_date"].min().normalize(), df["invoice_date"].max().normalize(), freq="D")
    date_dim = pd.DataFrame({"date": dates})
    date_dim["year"] = date_dim["date"].dt.year
    date_dim["quarter"] = date_dim["date"].dt.quarter
    date_dim["month_number"] = date_dim["date"].dt.month
    date_dim["month"] = date_dim["date"].dt.strftime("%B")
    date_dim["year_month"] = date_dim["date"].dt.strftime("%Y-%m")
    date_dim["weekday_number"] = date_dim["date"].dt.day_of_week + 1
    date_dim["weekday"] = date_dim["date"].dt.day_name()

    return {
        "sales_lines": sales,
        "invoice_summary": invoice,
        "monthly_sales": monthly,
        "daily_sales": daily,
        "weekday_sales": weekday,
        "hourly_sales": hour,
        "product_summary": product,
        "country_summary": country,
        "dim_products": dim_products,
        "dim_countries": dim_countries,
        "dim_customers": dim_customers,
        "customer_summary": customers,
        "cohort_retention": cohort_counts,
        "adjustment_summary": adjustments_summary,
        "reconciliation_bridge": signed_bridge(df),
        "cancellation_lines": cancellation_invoice,
        "quality_summary": quality,
        "date_dimension": date_dim,
    }


def statistical_summary(invoice: pd.DataFrame) -> dict:
    groups = [g["revenue_gbp"].to_numpy() for _, g in invoice.groupby("weekday", observed=True)]
    labels = list(invoice["weekday"].drop_duplicates())
    h_stat, p_value = stats.kruskal(*groups)
    n = len(invoice)
    k = len(groups)
    epsilon_sq = max(0.0, float((h_stat - k + 1) / (n - k)))
    rng = np.random.default_rng(SEED)
    values = invoice["revenue_gbp"].to_numpy()
    # Draw in bounded batches: this preserves the same invoice-level percentile
    # bootstrap while avoiding thousands of Python-level resampling loops.
    bootstrap_replicates = 2000
    batch_size = 64
    boot_parts = []
    for start in range(0, bootstrap_replicates, batch_size):
        batch_n = min(batch_size, bootstrap_replicates - start)
        indices = rng.integers(0, len(values), size=(batch_n, len(values)))
        boot_parts.append(values[indices].mean(axis=1))
    boot = np.concatenate(boot_parts)
    return {
        "weekday_kruskal_wallis_h": float(h_stat),
        "weekday_kruskal_wallis_p": float(p_value),
        "weekday_epsilon_squared": epsilon_sq,
        "weekday_groups_tested": labels,
        "invoice_count": int(n),
        "mean_invoice_gbp": float(invoice["revenue_gbp"].mean()),
        "mean_invoice_bootstrap_95_low": float(np.quantile(boot, .025)),
        "mean_invoice_bootstrap_95_high": float(np.quantile(boot, .975)),
        "bootstrap_replicates": bootstrap_replicates,
        "random_seed": SEED,
        "interpretation": "Exploratory invoice-level comparison. The same calendar weeks can contribute invoices to multiple weekdays; the test does not establish causation or adjust for seasonal confounding.",
    }


def make_visuals(outputs: dict[str, pd.DataFrame]) -> None:
    VISUALS_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"figure.dpi": 140, "savefig.dpi": 180, "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    palette = "#2563EB"
    monthly = outputs["monthly_sales"]
    fig, ax = plt.subplots(figsize=(10, 4.4)); ax.plot(monthly["month"], monthly["sales_revenue_gbp"] / 1e6, marker="o", color=palette, linewidth=2)
    ax.set(title="Monthly sales revenue", ylabel="Revenue (£ millions)", xlabel="Invoice month"); ax.tick_params(axis="x", rotation=45); ax.grid(axis="y", alpha=.2); fig.tight_layout(); fig.savefig(VISUALS_DIR / "01_monthly_sales_revenue.png"); plt.close(fig)

    product = outputs["product_summary"].head(12).sort_values("sales_revenue_gbp")
    fig, ax = plt.subplots(figsize=(9, 5)); ax.barh(product["stock_code"] + " " + product["description"].fillna(""), product["sales_revenue_gbp"] / 1000, color=palette)
    ax.set(title="Top products by positive sales revenue", xlabel="Revenue (£ thousands)"); ax.grid(axis="x", alpha=.2); fig.tight_layout(); fig.savefig(VISUALS_DIR / "02_top_products_revenue.png"); plt.close(fig)

    country = outputs["country_summary"].head(12).sort_values("sales_revenue_gbp")
    fig, ax = plt.subplots(figsize=(9, 5)); ax.barh(country["country"], country["sales_revenue_gbp"] / 1e6, color="#0F766E")
    ax.set(title="Top markets by positive sales revenue", xlabel="Revenue (£ millions)"); ax.grid(axis="x", alpha=.2); fig.tight_layout(); fig.savefig(VISUALS_DIR / "03_country_sales.png"); plt.close(fig)

    weekday = outputs["weekday_sales"]
    fig, ax = plt.subplots(figsize=(8, 4)); ax.bar(weekday["weekday"].astype(str), weekday["average_invoice_gbp"], color="#7C3AED")
    ax.set(title="Average invoice value by weekday", ylabel="Average invoice value (£)", xlabel="Invoice weekday"); ax.tick_params(axis="x", rotation=25); ax.grid(axis="y", alpha=.2); fig.tight_layout(); fig.savefig(VISUALS_DIR / "04_invoice_value_weekday.png"); plt.close(fig)

    cohort = outputs["cohort_completed"]
    pivot = cohort.pivot(index="cohort_month", columns="months_since_first_purchase", values="retention_pct")
    fig, ax = plt.subplots(figsize=(10, 6)); image = ax.imshow(pivot.to_numpy(dtype=float, na_value=np.nan), aspect="auto", cmap="Blues", vmin=0, vmax=100)
    ax.set_yticks(range(len(pivot)), [d.strftime("%Y-%m") for d in pivot.index]); ax.set_xticks(range(len(pivot.columns)), pivot.columns); ax.set(title="Customer retention across complete months", xlabel="Months since first purchase", ylabel="First-purchase cohort"); fig.colorbar(image, ax=ax, label="Customers retained (%)"); fig.tight_layout(); fig.savefig(VISUALS_DIR / "05_customer_cohort_retention.png"); plt.close(fig)

    segments = outputs["customer_summary"].groupby("rfm_segment").agg(customers=("customer_id", "nunique"), revenue=("monetary_gbp", "sum")).sort_values("customers")
    fig, ax = plt.subplots(figsize=(8, 4.4)); ax.barh(segments.index, segments["customers"], color="#D97706")
    ax.set(title="Customer count by RF segment", xlabel="Unique identified customers"); ax.grid(axis="x", alpha=.2); fig.tight_layout(); fig.savefig(VISUALS_DIR / "06_rfm_segments.png"); plt.close(fig)

    adjustments = outputs["adjustment_summary"]
    fig, ax = plt.subplots(figsize=(8, 4)); ax.bar(adjustments["transaction_type"], adjustments["adjustment_value_gbp"], color=["#DC2626" if x < 0 else "#0F766E" for x in adjustments["adjustment_value_gbp"]])
    ax.set(title="Cancellation and return or adjustment value", ylabel="Signed transaction value (£)"); ax.tick_params(axis="x", rotation=10); ax.grid(axis="y", alpha=.2); fig.tight_layout(); fig.savefig(VISUALS_DIR / "07_adjustment_values.png"); plt.close(fig)

    invoice = outputs["invoice_summary"]
    fig, ax = plt.subplots(figsize=(8, 4.5)); ax.hist(invoice["revenue_gbp"], bins=60, color=palette, alpha=.85)
    ax.set(title="Positive invoice-value distribution", xlabel="Invoice value (£)", ylabel="Invoices"); ax.grid(axis="y", alpha=.2); fig.tight_layout(); fig.savefig(VISUALS_DIR / "08_invoice_value_distribution.png"); plt.close(fig)


def build_sqlite(frame: pd.DataFrame, outputs: dict[str, pd.DataFrame]) -> Path:
    database_dir = ROOT / "database"
    database_dir.mkdir(parents=True, exist_ok=True)
    db_path = database_dir / "retail_analytics.db"
    with sqlite3.connect(db_path) as connection:
        frame.to_sql("cleaned_transactions", connection, if_exists="replace", index=False, chunksize=20_000)
        for name, table in outputs.items():
            table.to_sql(name, connection, if_exists="replace", index=False, chunksize=20_000)
        schema_path = ROOT / "sql" / "schema.sql"
        if schema_path.exists():
            connection.executescript(schema_path.read_text(encoding="utf-8"))
    return db_path


def validate_outputs(frame: pd.DataFrame, outputs: dict[str, pd.DataFrame], db_path: Path) -> dict:
    expected = float(outputs["sales_lines"]["line_value_gbp"].sum())
    checks = {
        "source_rows_reconcile": int(frame.attrs["raw_rows"]) == len(frame) + int(frame.attrs["exact_duplicate_rows_removed"]),
        "sales_lines_are_classified_sales": bool(outputs["sales_lines"]["transaction_type"].eq("sale").all()),
        "sales_quantities_positive": bool(outputs["sales_lines"]["quantity"].gt(0).all()),
        "sales_prices_positive": bool(outputs["sales_lines"]["unit_price"].gt(0).all()),
        "monthly_revenue_reconciles": bool(np.isclose(outputs["monthly_sales"]["sales_revenue_gbp"].sum(), expected, rtol=0, atol=0.0005)),
        "product_revenue_reconciles": bool(np.isclose(outputs["product_summary"]["sales_revenue_gbp"].sum(), expected, rtol=0, atol=0.0005)),
        "country_revenue_reconciles": bool(np.isclose(outputs["country_summary"]["sales_revenue_gbp"].sum(), expected, rtol=0, atol=0.0005)),
        "rfm_scores_in_range": bool(outputs["customer_summary"]["r_score"].between(1, 4).all() and outputs["customer_summary"]["f_score"].between(1, 4).all() and outputs["customer_summary"]["m_score"].between(1, 4).all()),
    }
    with sqlite3.connect(db_path) as connection:
        sql_total = float(connection.execute("SELECT SUM(line_value_gbp) FROM vw_positive_sales_lines").fetchone()[0])
        sql_invoices = int(connection.execute("SELECT SUM(invoice_count) FROM vw_monthly_sales").fetchone()[0])
        sql_products = pd.read_sql_query(
            "SELECT stock_code, description, revenue_mills, units_sold, invoice_count, abc_segment "
            "FROM vw_product_abc ORDER BY revenue_mills DESC, stock_code", connection)
        sql_bridge = pd.read_sql_query(
            "SELECT * FROM vw_signed_bridge ORDER BY transaction_type", connection)
    product = outputs["product_summary"]
    bridge = outputs["reconciliation_bridge"]
    columns = ["stock_code", "description", "revenue_mills", "units_sold", "invoice_count", "abc_segment"]
    comparison = product.assign(revenue_mills=(product.sales_revenue_gbp * 1000).round().astype("int64"))
    pd.testing.assert_frame_equal(comparison[columns], sql_products, check_dtype=False, check_exact=True)
    pd.testing.assert_frame_equal(bridge, sql_bridge, check_dtype=False, check_exact=True)
    signed = int(line_mills(frame).sum()) / 1000
    checks.update(
        sqlite_products_match=True, sqlite_bridge_matches=True,
        exclusive_codes=bool(product.stock_code.is_unique and product.abc_segment.isin(["A", "B", "C"]).all()
                             and len(product) == outputs["sales_lines"].stock_code.nunique()),
        complete_bridge=int(bridge.lines.sum()) == len(frame),
        signed_total_matches=bool(abs(bridge.signed_value_gbp.sum() - signed) < 0.0005),
        line_values_match=bool(abs(frame.line_value_gbp.sum() - signed) < 0.0005),
    )
    checks["sqlite_revenue_reconciles"] = bool(np.isclose(sql_total, expected, rtol=0, atol=0.0005))
    checks["sqlite_invoice_count_reconciles"] = sql_invoices == int(outputs["invoice_summary"]["invoice_no"].nunique())
    if not all(checks.values()):
        failed = [name for name, passed in checks.items() if not passed]
        raise AssertionError(f"Data reconciliation failed: {failed}")
    return {"checks": checks, "abc_counts": product.abc_segment.value_counts().sort_index().to_dict(),
            "signed_value_gbp": signed, "bridge": bridge.to_dict("records"),
            "positive_sales_revenue_gbp": expected, "sql_positive_sales_revenue_gbp": sql_total, "positive_sales_invoice_count": sql_invoices}


def write_report(outputs: dict[str, pd.DataFrame], audit: dict, stats_summary: dict) -> None:
    invoice = outputs["invoice_summary"]
    sales = outputs["sales_lines"]
    product = outputs["product_summary"]
    country = outputs["country_summary"]
    customers = outputs["customer_summary"]
    monthly = outputs["monthly_sales"]
    adj = outputs["adjustment_summary"]
    total_sales = float(sales["line_value_gbp"].sum())
    total_adjustments = float(adj["adjustment_value_gbp"].sum()) if not adj.empty else 0.0
    identified = customers["customer_id"].nunique()
    repeat_pct = float(customers["repeat_customer"].mean() * 100) if len(customers) else float("nan")
    top_product = product.iloc[0]
    top_country = country.iloc[0]
    peak_month = monthly.loc[monthly["sales_revenue_gbp"].idxmax()]
    bridge = outputs["reconciliation_bridge"]
    codes = product.groupby("abc_segment").size()
    lines = [
        "# Retail Sales Performance Analysis", "",
        "## Executive summary", "",
        f"The UCI Online Retail extract contains **{audit['raw_rows']:,} source lines** across **{audit['invoice_date_min']} to {audit['invoice_date_max']}**. After removing {audit['exact_duplicate_rows_removed']:,} verified exact duplicate rows, {audit['cleaned_rows']:,} lines remain. Positive sale lines total **£{total_sales:,.2f}** across {invoice['invoice_no'].nunique():,} invoices. Signed cancellation and return or adjustment lines total **£{total_adjustments:,.2f}**; these are reported separately from positive sales.",
        f"The largest revenue product is **{top_product['description']}** (£{top_product['sales_revenue_gbp']:,.2f}; {top_product['revenue_share_pct']:.2f}% of positive sales). The largest market is **{top_country['country']}** (£{top_country['sales_revenue_gbp']:,.2f}; {top_country['revenue_share_pct']:.2f}%). The highest positive-sales month is **{peak_month['month_label']}** (£{peak_month['sales_revenue_gbp']:,.2f}).",
        f"Customer analysis covers {identified:,} distinct customer IDs with valid positive sales. {repeat_pct:.1f}% have more than one positive-sales invoice in the observed extract. This is repeat purchasing within this historical window, not a general retention or lifetime-value estimate.",
        "", "## Business question and scope", "",
        "This project examines sales performance, product and market contribution, identified-customer purchasing, transaction adjustments, and calendar patterns for the UCI Online Retail dataset. It does not estimate profit, inventory availability, customer acquisition cost, or causal campaign effects because the source does not contain the required cost, inventory, marketing, or intervention data.",
        "", "## Data quality and preparation", "",
        f"- Raw rows: {audit['raw_rows']:,}; columns: {audit['raw_columns']}.\n- Exact duplicate rows removed: {audit['exact_duplicate_rows_removed']:,}. Only rows identical across all source columns are removed.\n- Customer IDs missing: {audit['missing_by_column_before_cleaning']['customer_id']:,}; these lines remain in aggregate analysis when otherwise valid but are excluded from customer-level work.\n- Descriptions missing: {audit['missing_by_column_before_cleaning']['description']:,}; no descriptions are invented.\n- Cancellation lines identified by invoice numbers beginning with C: {audit['cancellation_rows']:,}.\n- Other negative-quantity lines not marked as cancellation: {audit['return_or_adjustment_rows']:,}.\n- Positive sale lines (quantity and unit price both greater than zero, invoice not marked C): {audit['sale_rows']:,}.\n- Other rows, including zero or unusable values: {audit['other_rows']:,}.",
        "", "The source has no reliable cancellation-to-original-invoice key. Cancellation and return or adjustment values are therefore kept as signed amounts and reported separately; they are not described as confirmed refunds or matched returns. The source represents a historical extract, so its final month can be incomplete.",
        "", "## Sales and market performance", "",
        f"Positive sale value is calculated as quantity multiplied by unit price for valid positive sale lines. It totals **£{total_sales:,.2f}**. This is a transaction-value measure, not profit. The top 10 markets account for {country.head(10)['revenue_share_pct'].sum():.2f}% of positive sales. Month-to-month movement is descriptive; the extract spans just over one year and treats December 2010 as complete and December 2011 as partial.",
        "", "## Product performance", "",
        f"The top product by positive sales value is {top_product['description']} with £{top_product['sales_revenue_gbp']:,.2f} ({top_product['revenue_share_pct']:.2f}%). ABC groups classify products by cumulative positive-sales revenue share: A through 80%, B through 95%, and C above 95%. These are prioritisation bands, not profit or inventory classifications.",
        f"Each stock code receives one band. Rank by positive sales descending, then stock code ascending. Use the highest-revenue non-empty description, breaking ties alphabetically. A covers {codes.get('A', 0):,} codes, B {codes.get('B', 0):,} and C {codes.get('C', 0):,}. Charges and subsequently cancelled sales remain in scope.",
        "", "## Customer analytics", "",
        f"Customer metrics use non-missing customer IDs and positive sale lines only. The snapshot date is one day after the final sale date ({customers['snapshot_date'].max().date()}). RFM scores use tie-preserving percentile bands. Segment assignment uses only R and F. For scoring, recency is reversed so recent customers score higher, while frequency and monetary value score higher with larger values. Cohort retention tracks identified customers with at least one positive sale in subsequent observed months. Right-censoring means later cohorts have fewer observable months.",
        "", "## Returns, cancellations and reconciliation", "",
        f"There are {audit['cancellation_rows']:,} cancellation lines across {df_unique_cancellations(audit):,} cancellation invoices and {audit['return_or_adjustment_rows']:,} other negative-quantity lines. Signed adjustment value is **£{total_adjustments:,.2f}**. A net transaction-value view is positive sales plus signed adjustments; because the data cannot reliably pair these lines to original sales, it is not a reconciled cash refund or accounting net-sales figure.",
        "", "### All cleaned transactions", "",
        "| Class | Lines | Invoices | Negative prices | Signed GBP |",
        "|---|---:|---:|---:|---:|",
        *[f"| {r.transaction_type} | {r.lines:,} | {r.invoices:,} | {r.negative_price_lines:,} | {r.signed_value_gbp:,.3f} |" for r in bridge.itertuples()],
        "", f"All-line signed value is **£{bridge.signed_value_gbp.sum():,.2f}**. The other class includes negative-price entries outside the cancellation subtotal. Invoice counts may overlap. This is an arithmetic reconciliation, not accounting net sales.",
        "", "## Statistical analysis", "",
        f"A Kruskal-Wallis test compared positive invoice values across weekdays: H={stats_summary['weekday_kruskal_wallis_h']:.2f}, p={stats_summary['weekday_kruskal_wallis_p']:.4g}, epsilon-squared={stats_summary['weekday_epsilon_squared']:.4f}. The result is exploratory and does not account for calendar-week clustering or seasonal confounding. The mean positive invoice value is £{stats_summary['mean_invoice_gbp']:,.2f}, with a 2,000-replicate percentile bootstrap 95% interval of £{stats_summary['mean_invoice_bootstrap_95_low']:,.2f} to £{stats_summary['mean_invoice_bootstrap_95_high']:,.2f} (seed {SEED}). Neither result establishes that weekday causes spending differences.",
        "", "## Recommendations", "",
        "1. Review the leading products and their availability, pricing, and repeat-purchase patterns before making assortment changes; revenue rank alone does not show margin.\n2. Separate the United Kingdom market from smaller markets when planning service levels, because the dataset is geographically concentrated and country totals do not explain shipping or acquisition costs.\n3. Investigate the invoice and product lines behind cancellation and adjustment activity; the source does not identify the reason or match every cancellation to an original order.\n4. Use the identified-customer cohort and RFM outputs to form retention hypotheses, then validate them with a longer period and campaign or customer-contact data.\n5. Improve source capture and controls for customer IDs, descriptions, prices, and invoice corrections, while preserving an audit trail rather than silently dropping exceptions.",
        "", "## Limitations", "",
        "The dataset describes a single UK-based non-store retailer over a historical period from 2010 to 2011. It does not include cost, stock, discounts as a separate field, marketing activity, shipping cost, or reliable customer demographics. Missing customer IDs reduce customer-analysis coverage. Sales values are not profit. Negative lines cannot all be interpreted as refunds. The final observed month is incomplete. Findings are descriptive and should not be generalised to other retailers or current market conditions.",
        "", "## Reproducibility", "",
        "Run `python scripts/run_analysis.py`. The script downloads the UCI workbook if it is absent, creates local processed data and SQLite-ready outputs, generates figures, and writes this report. Raw and detailed processed transaction files are excluded from Git; source URL, attribution, and exact metric definitions are documented in `docs/`.",
        "", "## Dataset citation", "",
        f"Chen, D. (2015). *Online Retail* [Dataset]. UCI Machine Learning Repository. https://doi.org/{DOI}. Licensed CC BY 4.0."
    ]
    figures = "\n## Visual evidence\n\n" + "\n\n".join([
        "### Monthly positive sales\n\n![Monthly positive sales revenue](../visuals/01_monthly_sales_revenue.png)",
        "### Product contribution\n\n![Top products by positive sales revenue](../visuals/02_top_products_revenue.png)",
        "### Market contribution\n\n![Top markets by positive sales revenue](../visuals/03_country_sales.png)",
        "### Completed customer cohorts\n\n![Customer cohort retention](../visuals/05_customer_cohort_retention.png)",
        "### Adjustments\n\n![Cancellation and adjustment values](../visuals/07_adjustment_values.png)",
    ]) + "\n"
    lines.insert(lines.index("## Statistical analysis"), ac.narrative(outputs))
    report_body = "\n".join(lines) + "\n"
    report_body = report_body.replace("## Dataset citation", figures + "\n## Dataset citation")
    markdown = "---\ntitle: 'Retail Sales Performance Analysis'\nsubtitle: 'UCI Online Retail · Historical transaction analytics'\nformat:\n  html:\n    toc: true\n    toc-depth: 2\n    theme: cosmo\n    embed-resources: true\n---\n\n" + report_body
    (REPORTS_DIR / "retail_sales_analysis.md").write_text(markdown, encoding="utf-8")


def df_unique_cancellations(audit: dict) -> int:
    # The exact unique count is written by run_pipeline from the prepared frame.
    return int(audit.get("cancellation_invoices", 0))


def run() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    workbook = download_source()
    sha256 = hashlib.sha256(workbook.read_bytes()).hexdigest()
    frame, audit, source = load_and_clean(workbook, include_raw=True)
    audit["source_file"] = workbook.name
    audit["source_file_sha256"] = sha256
    audit["cancellation_invoices"] = int(frame.loc[frame["transaction_type"].eq("cancellation"), "invoice_no"].nunique())
    audit["raw_rows"] = int(len(frame) + audit["exact_duplicate_rows_removed"])
    frame.attrs["raw_rows"] = audit["raw_rows"]
    frame.attrs["exact_duplicate_rows_removed"] = audit["exact_duplicate_rows_removed"]
    outputs = aggregate_outputs(frame)
    original = set(outputs)
    diagnostics = ac.analyse(frame, source, outputs)
    additions = sorted(set(outputs) - original)
    stats_summary = statistical_summary(outputs["invoice_summary"])
    database_path = build_sqlite(frame, outputs)
    reconciliation = validate_outputs(frame, outputs, database_path)
    reconciliation["diagnostics"] = diagnostics
    reconciliation["checks"].update(ac.validate(outputs, database_path))
    SUMMARY_DIR.mkdir(parents=True, exist_ok=True)
    for name in additions:
        outputs[name].to_csv(SUMMARY_DIR / f"{name}.csv", index=False)
    frame.to_csv(PROCESSED_DIR / "cleaned_transactions.csv", index=False)
    for name, table in outputs.items():
        table.to_csv(PROCESSED_DIR / f"{name}.csv", index=False)
    for name in ["monthly_sales", "weekday_sales", "hourly_sales", "product_summary", "country_summary", "customer_summary", "cohort_retention", "adjustment_summary", "date_dimension", "dim_products", "dim_countries", "dim_customers", "reconciliation_bridge"]:
        outputs[name].to_csv(SUMMARY_DIR / f"{name}.csv", index=False)
    (REPORTS_DIR / "data_quality_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    (REPORTS_DIR / "statistical_results.json").write_text(json.dumps(stats_summary, indent=2), encoding="utf-8")
    (REPORTS_DIR / "reconciliation.json").write_text(json.dumps(reconciliation, indent=2), encoding="utf-8")
    make_visuals(outputs)
    write_report(outputs, audit, stats_summary)
    print(f"Source lines: {audit['raw_rows']:,}")
    print(f"Cleaned lines: {audit['cleaned_rows']:,}; exact duplicate rows removed: {audit['exact_duplicate_rows_removed']:,}")
    print(f"Positive sales: £{outputs['sales_lines']['line_value_gbp'].sum():,.2f}; invoice count: {outputs['invoice_summary']['invoice_no'].nunique():,}")
    print(f"SQLite database written to {database_path.relative_to(ROOT)}.")
    print(f"Reconciliation checks passed: {sum(reconciliation['checks'].values())}/{len(reconciliation['checks'])}.")
    print(f"Outputs written under {PROCESSED_DIR}, {REPORTS_DIR}, and {VISUALS_DIR}.")


if __name__ == "__main__":
    run()
