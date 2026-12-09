"""Batch inventory and FEFO allocation (SRS FR-07, BR-05, AC-07)."""

from datetime import date, timedelta

import pytest

from conftest import add_test_medicine
from modules import inventory
from modules.common import get_today


def test_fefo_takes_earliest_expiry_first():
    batches = [
        {"batch_id": 2, "quantity_available": 50, "expiry_date": date(2027, 3, 1)},
        {"batch_id": 1, "quantity_available": 30, "expiry_date": date(2027, 1, 10)},
    ]
    assert inventory.plan_fefo_allocation(batches, 40) == [(1, 30), (2, 10)]


def test_fefo_uses_only_one_batch_when_enough():
    batches = [{"batch_id": 1, "quantity_available": 30, "expiry_date": date(2027, 1, 10)},
               {"batch_id": 2, "quantity_available": 50, "expiry_date": date(2027, 3, 1)}]
    assert inventory.plan_fefo_allocation(batches, 20) == [(1, 20)]


def test_fefo_refuses_more_than_available():
    batches = [{"batch_id": 1, "quantity_available": 30, "expiry_date": date(2027, 1, 10)}]
    with pytest.raises(ValueError):
        inventory.plan_fefo_allocation(batches, 31)


def test_add_batch_and_validation(fresh_db):
    add_test_medicine("MED100")
    success, _ = inventory.add_batch("MED100", "B1", 100, "2099-01-01", get_today())
    assert success
    success, message = inventory.add_batch("MED100", "B1", 10, "2099-01-01")
    assert not success and "already exists" in message
    success, message = inventory.add_batch("MED100", "", 0, "not a date")
    assert not success
    assert "Batch number is required" in message and "Quantity" in message and "Expiry date" in message
    success, message = inventory.add_batch("NOPE", "B9", 10, "2099-01-01")
    assert not success and "does not exist" in message


def test_expiry_must_be_after_entry_date(fresh_db):
    add_test_medicine("MED100")
    success, message = inventory.add_batch("MED100", "B1", 10, "2020-01-01", "2020-06-01")
    assert not success and "after the stock entry date" in message


def test_adding_expired_batch_warns(fresh_db):
    add_test_medicine("MED100")
    success, message = inventory.add_batch("MED100", "OLD", 10, get_today() - timedelta(days=1))
    assert success and "already expired" in message


def test_expired_rule_is_on_and_after_expiry_date():
    today = date(2026, 12, 5)
    assert inventory.is_expired(date(2026, 12, 5), today)
    assert inventory.is_expired(date(2026, 12, 1), today)
    assert not inventory.is_expired(date(2026, 12, 6), today)


def test_update_batch_to_zero_and_no_negative(fresh_db):
    add_test_medicine("MED100")
    inventory.add_batch("MED100", "B1", 100, "2099-01-01")
    batch_id = int(inventory.get_batches("MED100")["batch_id"].iloc[0])
    success, _ = inventory.update_batch(batch_id, "B1", 0, "2099-01-01")
    assert success
    success, message = inventory.update_batch(batch_id, "B1", -5, "2099-01-01")
    assert not success


def test_stock_summary_separates_expired(fresh_db):
    add_test_medicine("MED100")
    today = get_today()
    inventory.add_batch("MED100", "OLD", 10, today - timedelta(days=3))
    inventory.add_batch("MED100", "NEW", 40, today + timedelta(days=100))
    summary = inventory.get_stock_summary(today)
    row = summary[summary["medicine_id"] == "MED100"].iloc[0]
    assert row["total_recorded_units"] == 50
    assert row["expired_units"] == 10
    assert row["non_expired_units"] == 40
