"""Expiry warnings and expiry-aware usable stock (SRS FR-08, FR-09, BR-04, AC-08, AC-09)."""

from datetime import date, timedelta

from modules import expiry

TODAY = date(2026, 12, 5)


def flat_forecast(units_per_day, days=30):
    """A forecast lookup with the same value every day, starting today."""
    lookup = {}
    for offset in range(days):
        lookup[TODAY + timedelta(days=offset)] = float(units_per_day)
    return lookup


def batch(number, quantity, days_until_expiry):
    return {"batch_number": number, "quantity_available": quantity,
            "expiry_date": TODAY + timedelta(days=days_until_expiry)}


def test_classify_expiry_with_each_warning_period():
    assert expiry.classify_expiry(TODAY, TODAY, 7) == "Expired"
    assert expiry.classify_expiry(TODAY - timedelta(days=1), TODAY, 7) == "Expired"
    assert expiry.classify_expiry(TODAY + timedelta(days=7), TODAY, 7) == "Near expiry"
    assert expiry.classify_expiry(TODAY + timedelta(days=8), TODAY, 7) == "OK"
    assert expiry.classify_expiry(TODAY + timedelta(days=15), TODAY, 15) == "Near expiry"
    assert expiry.classify_expiry(TODAY + timedelta(days=20), TODAY, 30) == "Near expiry"
    assert expiry.classify_expiry(TODAY + timedelta(days=31), TODAY, 30) == "OK"


def test_worked_example_from_documentation():
    """Forecast 10/day. A: 100 units, 5 days. B: 200 units, 30 days -> usable 250, at risk 50."""
    detail, summary = expiry.calculate_expiry_aware_stock(
        [batch("B", 200, 30), batch("A", 100, 5)], flat_forecast(10), TODAY
    )
    assert summary["usable_units"] == 250
    assert summary["at_risk_units"] == 50
    assert summary["non_expired_units"] == 300
    assert list(detail["batch_number"]) == ["A", "B"]  # FEFO order
    assert list(detail["expected_sellable"]) == [50, 200]


def test_expired_stock_is_never_usable():
    detail, summary = expiry.calculate_expiry_aware_stock(
        [batch("OLD", 80, 0), batch("NEW", 20, 100)], flat_forecast(10), TODAY
    )
    assert summary["expired_units"] == 80
    assert summary["usable_units"] == 20
    assert summary["recorded_units"] == 100


def test_forecast_demand_is_not_counted_twice():
    """Two batches expiring on the same day share the same 50 units of demand, not 50 each."""
    _, summary = expiry.calculate_expiry_aware_stock(
        [batch("X", 40, 5), batch("Y", 40, 5)], flat_forecast(10), TODAY
    )
    assert summary["usable_units"] == 50
    assert summary["at_risk_units"] == 30


def test_flat_rate_used_after_30_day_forecast():
    """Forecast: 10 days of 1 unit, then 20 days of 4 units -> 90 units, average 3 per day.
    Batch expiring in 100 days: 90 (forecast days) + 70 days x 3 (flat rate) = 300 sellable."""
    lookup = {}
    for offset in range(30):
        lookup[TODAY + timedelta(days=offset)] = 1.0 if offset < 10 else 4.0
    _, summary = expiry.calculate_expiry_aware_stock([batch("LONG", 500, 100)], lookup, TODAY)
    assert summary["usable_units"] == 300
    assert summary["at_risk_units"] == 200


def test_no_forecast_gives_warning_not_a_number(sample_db):
    result = expiry.get_expiry_aware_stock_for_medicine("MED009")
    assert result["ok"] is False
    assert "No AI forecast" in result["message"]


def test_expiry_report_on_sample_data(sample_db):
    report = expiry.get_expiry_report(30)
    statuses = dict(zip(report["batch_number"], report["expiry_status"]))
    assert statuses["ORS-B00"] == "Expired"
    assert statuses["CTZ-C01"] == "Near expiry"
    assert statuses["OMP-D01"] == "OK"
    seven_day = dict(zip(expiry.get_expiry_report(7)["batch_number"], expiry.get_expiry_report(7)["expiry_status"]))
    assert seven_day["AMX-E01"] == "OK"  # 12 days left: near expiry only for 15/30-day windows
