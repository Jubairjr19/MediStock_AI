"""Preprocessing: daily aggregation and documented zero-fill rule (SRS FR-03)."""

import pandas as pd

from ml.preprocessing import make_daily_series


def test_rows_on_same_day_are_added_and_gaps_become_zero():
    records = pd.DataFrame({
        "sale_date": ["2026-01-01", "2026-01-01", "2026-01-04"],
        "quantity_sold": [3, 5, 2],
    })
    daily, info = make_daily_series(records)
    assert list(daily["quantity"]) == [8.0, 0.0, 0.0, 2.0]
    assert info["days_with_several_rows"] == 1
    assert info["zero_filled_days"] == 2
    assert info["total_days"] == 4
    assert str(info["start_date"]) == "2026-01-01" and str(info["end_date"]) == "2026-01-04"


def test_unsorted_input_is_put_in_date_order():
    records = pd.DataFrame({"sale_date": ["2026-01-03", "2026-01-01", "2026-01-02"], "quantity_sold": [3, 1, 2]})
    daily, _ = make_daily_series(records)
    assert list(daily["quantity"]) == [1.0, 2.0, 3.0]


def test_empty_history():
    daily, info = make_daily_series(pd.DataFrame(columns=["sale_date", "quantity_sold"]))
    assert len(daily) == 0 and info["raw_rows"] == 0


def test_longest_gap_is_reported():
    records = pd.DataFrame({"sale_date": ["2026-01-01", "2026-01-02", "2026-03-01", "2026-03-02"],
                            "quantity_sold": [1, 1, 1, 1]})
    _, info = make_daily_series(records)
    assert info["longest_gap_days"] == 57  # 3 Jan .. 28 Feb have no record
