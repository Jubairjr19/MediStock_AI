"""Fictional sample data: reproducible, ends yesterday, loads correctly (SRS FR-14, AC-14)."""

from datetime import date, timedelta

from database import db
from modules import sample_data


def test_sales_are_reproducible_and_end_yesterday():
    holidays = sample_data.load_holiday_set_from_file()
    end_date = date(2026, 12, 4)
    first = sample_data.make_sales_table(end_date, holidays)
    second = sample_data.make_sales_table(end_date, holidays)
    assert first.equals(second)
    assert first["sale_date"].max() == "2026-12-04"
    assert first["sale_date"].min() == "2024-12-05"  # 730 days
    assert (first["quantity_sold"] >= 0).all()


def test_short_history_medicine_has_40_days():
    sales = sample_data.make_sales_table(date(2026, 12, 4), set())
    assert (sales["medicine_id"] == "MED009").sum() == 40


def test_load_sample_data(fresh_db):
    today = date.today()
    summary = sample_data.load_sample_data(today)
    assert summary["history_end"] == str(today - timedelta(days=1))
    assert db.count_rows("medicines") == 9
    assert db.count_rows("batches") == 15
    assert sample_data.is_sample_data_in_use()
    notes = db.read_table("SELECT notes FROM medicines")["notes"]
    assert notes.str.contains("FICTIONAL").all()
