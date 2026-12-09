"""Sales: manual FEFO sales, restore on delete/correct, CSV validation (SRS FR-02, FR-03, AC-02, AC-03)."""

from datetime import timedelta
from io import StringIO
from pathlib import Path

import pandas as pd

from conftest import add_test_medicine
from database import db
from modules import inventory, sales
from modules.common import date_to_text, get_today

DATA_FOLDER = Path(__file__).resolve().parent.parent / "data"


def quantities(medicine_id):
    batches = inventory.get_batches(medicine_id)
    return dict(zip(batches["batch_number"], batches["quantity_available"]))


def setup_stock():
    add_test_medicine("MED100")
    today = get_today()
    inventory.add_batch("MED100", "EXPIRED", 100, today - timedelta(days=2))
    inventory.add_batch("MED100", "FIRST", 30, today + timedelta(days=20))
    inventory.add_batch("MED100", "SECOND", 50, today + timedelta(days=200))
    return today


def test_manual_sale_uses_fefo_and_skips_expired(fresh_db):
    today = setup_stock()
    success, message = sales.add_manual_sale(today, "MED100", 40, deduct_stock=True)
    assert success, message
    assert quantities("MED100") == {"EXPIRED": 100, "FIRST": 0, "SECOND": 40}
    assert db.count_rows("sale_allocations") == 2


def test_sale_larger_than_usable_stock_is_blocked_and_nothing_saved(fresh_db):
    today = setup_stock()
    success, message = sales.add_manual_sale(today, "MED100", 81)  # usable = 80 (expired not counted)
    assert not success and "Not enough usable" in message
    assert db.count_rows("sales") == 0
    assert quantities("MED100") == {"EXPIRED": 100, "FIRST": 30, "SECOND": 50}


def test_sale_without_deduction_keeps_stock(fresh_db):
    today = setup_stock()
    success, _ = sales.add_manual_sale(today, "MED100", 10, deduct_stock=False)
    assert success
    assert quantities("MED100") == {"EXPIRED": 100, "FIRST": 30, "SECOND": 50}


def test_delete_sale_restores_exact_batches(fresh_db):
    today = setup_stock()
    sales.add_manual_sale(today, "MED100", 40)
    sales_id = int(sales.get_sales("MED100")["sales_id"].iloc[0])
    success, message = sales.delete_sale(sales_id)
    assert success and "40 unit(s) were returned" in message
    assert quantities("MED100") == {"EXPIRED": 100, "FIRST": 30, "SECOND": 50}
    assert db.count_rows("sale_allocations") == 0


def test_correct_sale_reallocates_stock(fresh_db):
    today = setup_stock()
    sales.add_manual_sale(today, "MED100", 40)
    sales_id = int(sales.get_sales("MED100")["sales_id"].iloc[0])
    success, _ = sales.update_sale(sales_id, today, 10)
    assert success
    assert quantities("MED100") == {"EXPIRED": 100, "FIRST": 20, "SECOND": 50}
    success, message = sales.update_sale(sales_id, today, 500)
    assert not success
    assert quantities("MED100") == {"EXPIRED": 100, "FIRST": 20, "SECOND": 50}  # unchanged after failure


def test_manual_sale_validation(fresh_db):
    add_test_medicine("MED100")
    tomorrow = get_today() + timedelta(days=1)
    success, message = sales.add_manual_sale(tomorrow, "NOPE", 0)
    assert not success
    assert "future" in message and "does not exist" in message and "at least 1" in message


def make_csv(text):
    return pd.read_csv(StringIO(text), dtype=str, keep_default_na=False)


def test_csv_missing_column(fresh_db):
    valid, rejected, problem = sales.validate_sales_csv(make_csv("sale_date,quantity_sold\n2026-01-01,4\n"))
    assert "Missing required column(s): medicine_id" in problem


def test_csv_every_invalid_row_has_a_reason(fresh_db):
    add_test_medicine("MED100")
    sales.add_manual_sale("2026-01-05", "MED100", 3, deduct_stock=False)  # already in database
    future = date_to_text(get_today() + timedelta(days=3))
    csv_text = (
        "sale_date,medicine_id,quantity_sold\n"
        "2026-01-01,MED100,10\n"          # line 2 valid
        "2026-13-01,MED100,5\n"           # line 3 bad date
        f"{future},MED100,5\n"            # line 4 future
        "2026-01-02,MED999,5\n"           # line 5 unknown medicine
        "2026-01-03,MED100,-4\n"          # line 6 negative
        "2026-01-04,MED100,2.5\n"         # line 7 decimal
        ",MED100,\n"                      # line 8 missing values
        "2026-01-05,MED100,7\n"           # line 9 already in database
        "2026-01-06,MED100,1\n"           # line 10 duplicate in file
        "2026-01-06,MED100,2\n"           # line 11 duplicate in file
    )
    valid, rejected, problem = sales.validate_sales_csv(make_csv(csv_text))
    assert problem == ""
    assert len(valid) == 1 and len(rejected) == 9
    reasons = dict(zip(rejected["csv_line"], rejected["reason"]))
    assert "not a valid YYYY-MM-DD date" in reasons[3]
    assert "in the future" in reasons[4]
    assert "does not exist" in reasons[5]
    assert "negative" in reasons[6]
    assert "not a whole number" in reasons[7]
    assert "sale_date is missing" in reasons[8] and "quantity_sold is missing" in reasons[8]
    assert "already exist in the database" in reasons[9]
    assert "also appears on line(s) 11" in reasons[10]
    assert "also appears on line(s) 10" in reasons[11]


def test_csv_import_is_history_only(fresh_db):
    setup_stock()
    before = quantities("MED100")
    valid, rejected, _ = sales.validate_sales_csv(make_csv("sale_date,medicine_id,quantity_sold\n2026-02-01,med100,9\n"))
    assert sales.import_valid_rows(valid) == 1
    stored = sales.get_sales("MED100")
    assert stored["source"].iloc[0] == "csv_import"
    assert quantities("MED100") == before  # stock unchanged
    # importing the same file again is rejected as a duplicate
    valid, rejected, _ = sales.validate_sales_csv(make_csv("sale_date,medicine_id,quantity_sold\n2026-02-01,MED100,9\n"))
    assert len(valid) == 0 and "already exist" in rejected["reason"].iloc[0]


def test_example_invalid_file_in_data_folder(sample_db):
    table = pd.read_csv(DATA_FOLDER / "sample_invalid_sales.csv", dtype=str, keep_default_na=False)
    valid, rejected, problem = sales.validate_sales_csv(table)
    assert problem == ""
    assert len(table) == 11
    assert len(valid) == 2          # the two good rows on lines 2 and 3
    assert len(rejected) == 9       # every other row, each with a reason
    assert (rejected["reason"] != "").all()
