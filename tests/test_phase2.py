"""Regression anchors for the UCI extract and small independent fixtures."""
from pathlib import Path
import json

import pandas as pd
import pytest

from scripts import analytical_consistency as ac

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return pd.read_csv(ROOT / "outputs" / "summary" / (name + ".csv"), dtype={"stock_code": str})


def test_merchandise_identity_and_scope():
    for code in ["D", "CRUK", "POST", "DOT", "C2", "23444", "23574", "B", "S", "M",
                 "BANK CHARGES", "AMAZONFEE", "22016", "GIFT_0001_10"]:
        assert ac.classify(code) != "merchandise"
    assert ac.classify("23843") == ac.classify("DCGS0003") == "merchandise"
    assert ac.classify("unknown", False) == "unverified"
    p = read("product_rankings").set_index("stock_code")
    assert p.loc["23843", "merchandise_rank"] == 2
    assert pd.isna(p.loc["23843", "sensitivity_rank"])
    assert p.loc["23843", "signed_gbp"] == 0
    assert p.loc[p.eligible, "positive_gbp"].sum() == pytest.approx(10245830.993, abs=.0001)


def test_abc_remains_all_code_and_exclusive():
    p = read("product_summary")
    assert p.stock_code.is_unique and "DOT" in set(p.stock_code)
    assert set(p.stock_code) == set(read("product_rankings").stock_code)
    assert p.abc_segment.value_counts().to_dict() == {"A": 794, "B": 969, "C": 2049}


def test_tie_invariance_and_rf_only_assignment():
    sample = pd.DataFrame({"recency_days": [2, 3, 2, 1, 4, 2],
                           "frequency": [1, 2, 2, 1, 2, 3],
                           "monetary_gbp": [5., 2., 5., 2., 2., 1.]})
    a = ac.score(sample)
    pd.testing.assert_frame_equal(a, ac.score(sample.iloc[::-1]).sort_index())
    assert a.rfm_segment.equals(ac.score(sample.assign(monetary_gbp=7)).rfm_segment)
    for col, key in zip(sample.columns, ["r_score", "f_score", "m_score"]):
        assert a.groupby(col)[key].nunique().max() == 1


def test_segments_reconcile():
    c = read("customer_summary")
    segments = read("segment_summary")
    assert c.customer_id.is_unique and c.rfm_segment.notna().all()
    assert c.frequency.gt(1).equals(c.repeat_customer)
    assert c.groupby("rfm_segment").size().to_dict() == segments.set_index("rfm_segment").customers.to_dict()
    assert len(c) == 4338
    assert segments.sales_gbp.sum() == pytest.approx(8887208.894, abs=.0001)
    assert c.loc[c.frequency.eq(1), "f_score"].nunique() == 1


@pytest.mark.parametrize("name", ["coverage_country", "coverage_month"])
def test_coverage(name):
    a = read(name)
    assert (a.identified_invoices + a.unidentified_invoices == a.invoices).all()
    assert a.identified_invoices.sum() == 18532
    assert a.invoices.sum() == 19960
    assert (a.identified_gbp + a.unidentified_gbp - a.sales_gbp).abs().max() < .0005
    assert a.unidentified_gbp.sum() == pytest.approx(1754901.91, abs=.0001)


def test_zero_is_observed_and_future_is_null():
    sample = pd.DataFrame({"customer_id": [1, 1, 2], "invoice_date":
                           pd.to_datetime(["2020-01-01", "2020-03-01", "2020-03-03"])})
    grid, complete, _ = ac.retention(sample, pd.Timestamp("2020-03-09"))
    assert complete.retention_pct.tolist() == [100, 0]
    assert grid.query("status == 'future'").retention_pct.isna().all()
    assert len(grid.query("status == 'partial'")) == 2


def test_completed_and_weighted():
    a = read("cohort_observations")
    assert a.status.value_counts().to_dict() == {"future": 78, "complete": 78, "partial": 13}
    assert a.retention_pct.isna().equals(a.status.eq("future"))
    assert a.loc[a.status.eq("partial"), "observation_month"].eq("2011-12-01").all()
    b = read("cohort_completed")
    assert b.status.eq("complete").all()
    t = b.groupby("months_since_first_purchase")
    expected = 100 * t.customers.sum() / t.cohort_size.sum()
    assert (read("retention_weighted").retention_pct - expected).abs().max() < 1e-8
    assert expected.iloc[1] == pytest.approx(100 * 940 / 3974)


def test_weekdays_and_hour_sensitivity():
    w = read("weekday_analysis").set_index("weekday")
    assert "Saturday" not in w.index
    assert w.sales_revenue_gbp.idxmax() == "Thursday"
    assert (w.sales_revenue_gbp / w.observed_dates - w.mean_daily_gbp).abs().max() < .0001
    assert w.mean_daily_gbp.idxmax() == "Tuesday"
    h = read("hourly_analysis").set_index("hour")
    assert h.sales_revenue_gbp.idxmax() == 10
    assert h.without_top10_gbp.idxmax() == 12


def test_calendar_vs_clock():
    m = read("monthly_periods")
    assert m.status.tolist() == ["complete"] * 12 + ["partial"]
    assert pd.isna(m.month_over_month_pct.iloc[-1])
    d = read("matched_periods").query("basis == 'clock'")
    assert d.through.str.endswith("12:50:00").all()
    assert d.iloc[-1].without_event_growth_pct == pytest.approx(11.534053, abs=.00001)


def test_duplicate_and_signed_values():
    d = read("duplicate_sensitivity").set_index("metric")
    assert d.loc["rows", "delta"] == -5268
    assert d.loc["positive_gbp", "delta"] == -24573.74
    assert d.loc["signed_gbp", "delta"] == -21740.98
    assert d.loc["invoices", "delta"] == 0
    assert d.loc["signed_gbp", "after"] == pytest.approx(read("reconciliation_bridge").signed_value_gbp.sum(), abs=.0001)
    assert ac.differences({"x": -10}, {"x": -8}).set_index("metric").loc["x", "change_pct"] == 20


def test_dashboard_uses_completed_cohorts_and_rf():
    html = (ROOT / "reports/retail_sales_dashboard.html").read_text(encoding="utf8")
    data, _ = json.JSONDecoder().raw_decode(html.split("const D=", 1)[1])
    assert all(r["status"] == "complete" for r in data["cohorts"])
    assert {r["rfm_segment"]:r["customers"] for r in data["segments"]} == read("segment_summary").set_index("rfm_segment").customers.to_dict()
    assert "Cancellation value ratio" in html and "Negative Entry Rate" not in html

