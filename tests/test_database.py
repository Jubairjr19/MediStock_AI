"""Database initialisation and integrity rules (SRS 5.5, NFR-05)."""

import sqlite3

import pytest

from database import db


def test_all_tables_are_created(fresh_db):
    tables = set(db.read_table("SELECT name FROM sqlite_master WHERE type = 'table'")["name"])
    for name in ["medicines", "sales", "batches", "sale_allocations", "holidays", "forecast_runs",
                 "forecast_values"]:
        assert name in tables


def test_initialization_can_run_twice(fresh_db):
    db.initialize_database()
    db.initialize_database()
    assert db.count_rows("medicines") == 0


def test_foreign_key_blocks_sale_for_unknown_medicine(fresh_db):
    with pytest.raises(sqlite3.IntegrityError):
        db.run_sql("INSERT INTO sales (sale_date, medicine_id, quantity_sold, source) "
                   "VALUES ('2026-01-01', 'NOPE', 5, 'manual')")


def test_negative_quantity_is_blocked_by_database(fresh_db):
    db.run_sql("INSERT INTO medicines VALUES ('M1', 'Name', 'Cat', 5, 10, NULL, '')")
    with pytest.raises(sqlite3.IntegrityError):
        db.run_sql("INSERT INTO batches (medicine_id, batch_number, quantity_available, expiry_date) "
                   "VALUES ('M1', 'B1', -5, '2030-01-01')")
