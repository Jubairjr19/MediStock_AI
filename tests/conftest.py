"""
tests/conftest.py - shared test setup ("fixtures").

Every test uses its OWN temporary database file, so tests never touch medistock.db
and never affect each other.

    fresh_db   -> an empty database with all tables
    sample_db  -> a copy of a database filled with the fictional sample data,
                  with AI forecasts already trained for MED001, MED002 and MED003
"""

import os
import shutil

import pytest

from database import db


@pytest.fixture
def fresh_db(tmp_path, monkeypatch):
    database_file = tmp_path / "test.db"
    monkeypatch.setenv("MEDISTOCK_DB_PATH", str(database_file))
    db.initialize_database()
    return database_file


@pytest.fixture(scope="session")
def trained_sample_template(tmp_path_factory):
    """Build the sample database once per test run (training takes a few seconds)."""
    from ml.forecasting import run_forecast_for_medicine
    from modules.sample_data import load_sample_data

    template = tmp_path_factory.mktemp("template") / "sample.db"
    old_value = os.environ.get("MEDISTOCK_DB_PATH")
    os.environ["MEDISTOCK_DB_PATH"] = str(template)
    try:
        load_sample_data()
        for medicine_id in ["MED001", "MED002", "MED003"]:
            run_forecast_for_medicine(medicine_id)
    finally:
        if old_value is None:
            del os.environ["MEDISTOCK_DB_PATH"]
        else:
            os.environ["MEDISTOCK_DB_PATH"] = old_value
    return template


@pytest.fixture
def sample_db(trained_sample_template, tmp_path, monkeypatch):
    database_file = tmp_path / "sample_copy.db"
    shutil.copy(trained_sample_template, database_file)
    monkeypatch.setenv("MEDISTOCK_DB_PATH", str(database_file))
    return database_file


def add_test_medicine(medicine_id="MED100", lead_time=5, safety_stock=20):
    """Helper used by several test files."""
    from modules.medicine import add_medicine

    success, message = add_medicine(medicine_id, f"Test medicine {medicine_id}", "Test", lead_time, safety_stock,
                                    "10")
    assert success, message
    return medicine_id
