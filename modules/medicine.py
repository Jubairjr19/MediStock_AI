"""
modules/medicine.py - add, view, search, update and remove medicines (SRS FR-01).

Every function that changes data returns (success, message) so the page can
show a green success box or a red error box.
"""

import sqlite3

from database import db
from modules.common import is_blank, parse_whole_number


def validate_medicine(medicine_id, medicine_name, category, lead_time, safety_stock, unit_price):
    """Check a medicine's fields. Returns a list of error messages (empty list = valid)."""
    errors = []
    if is_blank(medicine_id):
        errors.append("Medicine ID is required (for example MED010).")
    elif " " in str(medicine_id).strip():
        errors.append("Medicine ID must not contain spaces.")
    if is_blank(medicine_name):
        errors.append("Medicine name is required.")
    if is_blank(category):
        errors.append("Category is required.")

    lead_time_number = parse_whole_number(lead_time)
    if lead_time_number is None or lead_time_number < 1:
        errors.append("Supplier lead time must be a whole number of at least 1 day.")

    safety_stock_number = parse_whole_number(safety_stock)
    if safety_stock_number is None or safety_stock_number < 0:
        errors.append("Safety stock must be a whole number of 0 or more units.")

    if not is_blank(unit_price):
        try:
            if float(unit_price) < 0:
                errors.append("Unit price cannot be negative.")
        except ValueError:
            errors.append("Unit price must be a number.")
    return errors


def _clean_price(unit_price):
    """Empty price -> None (it is optional), otherwise a float."""
    if is_blank(unit_price):
        return None
    return float(unit_price)


def add_medicine(medicine_id, medicine_name, category, lead_time, safety_stock, unit_price=None, notes=""):
    """Add a new medicine after validation."""
    errors = validate_medicine(medicine_id, medicine_name, category, lead_time, safety_stock, unit_price)
    if errors:
        return False, " ".join(errors)

    medicine_id = str(medicine_id).strip().upper()
    if get_medicine(medicine_id) is not None:
        return False, f"Medicine ID {medicine_id} already exists. Please use a different ID."
    try:
        db.run_sql(
            "INSERT INTO medicines (medicine_id, medicine_name, category, supplier_lead_time_days, "
            "safety_stock_units, unit_price, notes) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                medicine_id,
                str(medicine_name).strip(),
                str(category).strip(),
                parse_whole_number(lead_time),
                parse_whole_number(safety_stock),
                _clean_price(unit_price),
                str(notes or "").strip(),
            ),
        )
    except sqlite3.IntegrityError:
        return False, f"A medicine named '{str(medicine_name).strip()}' already exists."
    return True, f"Medicine {medicine_id} added."


def update_medicine(medicine_id, medicine_name, category, lead_time, safety_stock, unit_price=None, notes=""):
    """Update an existing medicine (the ID itself cannot change)."""
    if get_medicine(medicine_id) is None:
        return False, f"Medicine {medicine_id} was not found."
    errors = validate_medicine(medicine_id, medicine_name, category, lead_time, safety_stock, unit_price)
    if errors:
        return False, " ".join(errors)
    try:
        db.run_sql(
            "UPDATE medicines SET medicine_name = ?, category = ?, supplier_lead_time_days = ?, "
            "safety_stock_units = ?, unit_price = ?, notes = ? WHERE medicine_id = ?",
            (
                str(medicine_name).strip(),
                str(category).strip(),
                parse_whole_number(lead_time),
                parse_whole_number(safety_stock),
                _clean_price(unit_price),
                str(notes or "").strip(),
                medicine_id,
            ),
        )
    except sqlite3.IntegrityError:
        return False, f"Another medicine is already named '{str(medicine_name).strip()}'."
    return True, f"Medicine {medicine_id} updated."


def get_medicine(medicine_id):
    """One medicine as a dictionary, or None if it does not exist."""
    row = db.read_one("SELECT * FROM medicines WHERE medicine_id = ?", (str(medicine_id).strip().upper(),))
    if row is None:
        return None
    return dict(row)


def get_all_medicines(search_text="", category="All"):
    """All medicines, optionally filtered by search text (ID or name) and category."""
    sql = "SELECT * FROM medicines WHERE 1 = 1"
    params = []
    if search_text and search_text.strip():
        sql = sql + " AND (medicine_id LIKE ? OR medicine_name LIKE ?)"
        pattern = "%" + search_text.strip() + "%"
        params.extend([pattern, pattern])
    if category and category != "All":
        sql = sql + " AND category = ?"
        params.append(category)
    sql = sql + " ORDER BY medicine_id"
    return db.read_table(sql, tuple(params))


def get_categories():
    """List of categories that are already used."""
    table = db.read_table("SELECT DISTINCT category FROM medicines ORDER BY category")
    return list(table["category"])


def count_dependent_records(medicine_id):
    """How many sales rows and batches belong to a medicine."""
    sales_row = db.read_one("SELECT COUNT(*) AS total FROM sales WHERE medicine_id = ?", (medicine_id,))
    batch_row = db.read_one("SELECT COUNT(*) AS total FROM batches WHERE medicine_id = ?", (medicine_id,))
    return sales_row["total"], batch_row["total"]


def delete_medicine(medicine_id):
    """Remove a medicine safely (SRS 5.5, approved decision 5).

    Deletion is BLOCKED while sales records or batches still exist, because
    removing the medicine would leave those records pointing at nothing and
    would destroy sales history the AI needs.
    Saved forecasts are only calculated results, so they are removed with it.
    """
    if get_medicine(medicine_id) is None:
        return False, f"Medicine {medicine_id} was not found."
    sales_count, batch_count = count_dependent_records(medicine_id)
    if sales_count > 0 or batch_count > 0:
        return False, (
            f"Deletion blocked: {medicine_id} still has {sales_count} sales record(s) and "
            f"{batch_count} inventory batch(es). Deleting it would leave these records without "
            f"a medicine and would remove sales history used for forecasting. "
            f"Delete or correct those records first."
        )
    connection = db.get_connection()
    try:
        connection.execute(
            "DELETE FROM forecast_values WHERE run_id IN (SELECT run_id FROM forecast_runs WHERE medicine_id = ?)",
            (medicine_id,),
        )
        connection.execute("DELETE FROM forecast_runs WHERE medicine_id = ?", (medicine_id,))
        connection.execute("DELETE FROM medicines WHERE medicine_id = ?", (medicine_id,))
        connection.commit()
    finally:
        connection.close()
    return True, f"Medicine {medicine_id} removed."
