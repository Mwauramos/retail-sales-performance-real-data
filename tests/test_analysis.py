import pandas as pd

from scripts.run_analysis import classify_transactions


def test_classifies_cancellations_before_negative_quantity():
    df = pd.DataFrame({
        "invoice_no": ["C12345", "12346", "12347", "12348", "12349"],
        "quantity": [-2, -1, 1, 0, 2],
        "unit_price": [5.0, 5.0, 5.0, 5.0, 0.0],
    })
    assert classify_transactions(df).tolist() == [
        "cancellation", "return_or_adjustment", "sale", "other", "other"
    ]


def test_missing_inputs_are_classified_as_other():
    df = pd.DataFrame({
        "invoice_no": ["12345", "12346"],
        "quantity": [None, 1],
        "unit_price": [5.0, None],
    })
    assert classify_transactions(df).tolist() == ["other", "other"]
