"""Phase 1 regression checks. Unit tests need no external dataset."""
import json
import sqlite3
from collections import Counter
from pathlib import Path

import pandas as pd
import pytest

from scripts.run_analysis import product_summary, signed_bridge

ROOT = Path(__file__).resolve().parents[1]


def sample():
    return pd.DataFrame([
        ("A", "Zulu", "1", 1, 40),
        ("A", "Alpha", "1", 2, 20),
        ("B", "Blue", "2", 1, 15),
        ("C", None, "3", 1, 5),
    ], columns=["stock_code", "description", "invoice_no", "quantity", "unit_price"])


def test_one_row_per_code_and_exact_boundaries():
    result = product_summary(sample())
    assert result.stock_code.tolist() == ["A", "B", "C"]
    assert result.abc_segment.tolist() == ["A", "B", "C"]
    assert result.cumulative_revenue_share_pct.tolist() == [80, 95, 100]
    assert result.loc[0, "invoice_count"] == 1
    assert result.loc[0, "units_sold"] == 3
    assert pd.isna(result.loc[2, "description"])


def test_description_and_code_ties_are_deterministic():
    frame = sample()
    assert product_summary(frame).loc[0, "description"] == "Alpha"
    frame.loc[0, "unit_price"] = 41
    frame.loc[3, "unit_price"] = 15
    expected = product_summary(frame)
    assert expected.loc[0, "description"] == "Zulu"
    assert expected.stock_code.tolist() == ["A", "B", "C"]
    pd.testing.assert_frame_equal(expected, product_summary(frame.iloc[::-1]))


def test_signed_bridge_preserves_other_and_zero_prices():
    frame = sample()
    frame["transaction_type"] = ["sale", "cancellation", "other", "return_or_adjustment"]
    frame["quantity"] = [1, -1, 1, -3]
    frame["unit_price"] = [1.005, 0.25, -0.125, 0]
    bridge = signed_bridge(frame).set_index("transaction_type")
    assert bridge.signed_value_gbp.sum() == pytest.approx(0.63)
    assert bridge.loc["other", "negative_price_lines"] == 1
    assert bridge.loc["return_or_adjustment", "zero_price_lines"] == 1


def test_sql_uses_same_canonical_and_invoice_rules():
    frame = sample()
    frame["transaction_type"] = "sale"
    for name in ["customer_id", "country", "invoice_date"]:
        frame[name] = "test"
    frame["line_value_gbp"] = frame.quantity * frame.unit_price
    with sqlite3.connect(":memory:") as db:
        frame.to_sql("cleaned_transactions", db, index=False)
        db.executescript((ROOT / "sql/schema.sql").read_text(encoding="utf8"))
        rows = db.execute("SELECT stock_code, description, invoice_count, abc_segment "
                          "FROM vw_product_abc ORDER BY stock_code").fetchall()
    assert rows == [("A", "Alpha", 1, "A"), ("B", "Blue", 1, "B"), ("C", None, 1, "C")]


def test_published_uci_summaries():
    summary = ROOT / "outputs/summary"
    products = pd.read_csv(summary / "product_summary.csv", dtype={"stock_code": str})
    assert products.stock_code.is_unique
    assert Counter(products.abc_segment) == {"A": 794, "B": 969, "C": 2049}
    assert products.sales_revenue_gbp.sum() == pytest.approx(10642110.804, abs=0.0001)
    bridge = pd.read_csv(summary / "reconciliation_bridge.csv").set_index("transaction_type")
    assert bridge.lines.sum() == 536641
    assert bridge.loc["other", "negative_price_lines"] == 2
    assert bridge.loc["other", "signed_value_gbp"] == -22124.12
    assert bridge.loc["return_or_adjustment", "zero_price_lines"] == 1336
    assert bridge.signed_value_gbp.sum() == pytest.approx(9726006.954, abs=0.0001)


def test_html_reconciles_with_published_results():
    report = (ROOT / "reports/retail_sales_dashboard.html").read_text(encoding="utf8")
    data, _ = json.JSONDecoder().raw_decode(report.split("const D=", 1)[1])
    assert "x.transaction_type==='return_or_adjustment'" in report
    assert "x.transaction_type!=='cancellation'" not in report
    kinds = {row["transaction_type"]: row for row in data["adjustment_kinds"]}
    assert kinds["return_or_adjustment"]["lines"] == 1336
    assert kinds["return_or_adjustment"]["adjustment_value_gbp"] == 0
    assert kinds["other"]["lines"] == 1176
    assert data["signed_total"] == 9726006.954
    assert data["bridge"] == json.loads((ROOT / "reports/reconciliation.json").read_text())["bridge"]
    products = pd.read_csv(ROOT / "outputs/summary/product_summary.csv", dtype={"stock_code": str})
    pd.testing.assert_frame_equal(products, pd.DataFrame(data["products"]), check_dtype=False,
                                  rtol=0, atol=1e-8)
