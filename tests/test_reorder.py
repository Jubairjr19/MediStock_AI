"""Reorder point, alerts and suggested quantity (SRS FR-10, FR-11, BR-01..03, BR-07, AC-10, AC-11)."""

from datetime import date, timedelta

import pandas as pd

from modules import reorder


def test_reorder_point_example_from_srs():
    assert reorder.calculate_reorder_point(10, 5, 20) == 70


def test_suggested_quantity_example():
    """Forecast 10/day, period 35 days -> 350 + 20 safety - 250 usable = 120."""
    assert reorder.calculate_suggested_quantity(350, 20, 250) == 120


def test_suggested_quantity_never_negative_and_rounds_up():
    assert reorder.calculate_suggested_quantity(100, 10, 500) == 0
    assert reorder.calculate_suggested_quantity(100.2, 0, 0) == 101


def test_two_separate_alerts():
    # usable, reorder point, safety stock
    assert reorder.check_alerts(80, 70, 20) == (False, False)
    assert reorder.check_alerts(70, 70, 20) == (True, False)   # "reaches" the reorder point
    assert reorder.check_alerts(20, 70, 20) == (True, True)    # low stock as well
    assert reorder.alert_status_text(True, True) == "LOW STOCK + REORDER"
    assert reorder.alert_status_text(True, False) == "REORDER"


def test_average_daily_demand_counts_zero_days():
    start = date(2026, 11, 1)
    daily = pd.DataFrame({"date": [start + timedelta(days=i) for i in range(40)],
                          "quantity": [0.0] * 10 + [10.0] * 15 + [0.0] * 15})
    result = reorder.average_daily_demand_from_history(daily, 30)
    assert result["average"] == 5.0               # 150 units / 30 days
    assert "(30 days)" in result["period"]
    short = reorder.average_daily_demand_from_history(daily.head(12), 30)
    assert "Only 12 days" in short["note"]


def test_reorder_table_on_sample_data(sample_db):
    table = reorder.build_reorder_table()
    rows = table.set_index("medicine_id")
    # MED003: usable 50 <= safety stock 60 -> both alerts
    assert rows.loc["MED003", "status"] == "LOW STOCK + REORDER"
    # MED002: expired batch and at-risk units are excluded from usable stock
    assert rows.loc["MED002", "expired_units"] == 50
    assert rows.loc["MED002", "at_risk_units"] > 0
    assert rows.loc["MED002", "usable_units"] == (rows.loc["MED002", "recorded_units"]
                                                  - rows.loc["MED002", "expired_units"]
                                                  - rows.loc["MED002", "at_risk_units"])
    # no forecast saved -> not calculated, and the reason is given
    assert rows.loc["MED009", "status"] == "Not calculated"
    assert "No AI forecast" in rows.loc["MED009", "notes"]
    # the reorder point shown matches the formula with the values shown
    row = rows.loc["MED001"]
    expected = round(row["average_daily_demand"] * row["supplier_lead_time_days"] + row["safety_stock_units"], 1)
    assert abs(row["reorder_point"] - expected) < 0.2


def test_demand_methods_all_work(sample_db):
    for method in reorder.DEMAND_METHODS:
        table = reorder.build_reorder_table(method, 30)
        assert table.set_index("medicine_id").loc["MED001", "average_daily_demand"] > 0
