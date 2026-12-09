"""
modules/sales.py - recording, correcting, deleting and importing sales (SRS FR-02).

Approved rules:
 * CSV-imported sales are HISTORY ONLY. They never change batch stock.
 * A manual sale can deduct stock with FEFO ("Deduct from stock" option, on by default).
   The batches used are saved in sale_allocations.
 * Deleting or correcting a manual sale first gives the units back to exactly the
   batches they came from (using sale_allocations).
 * All stock changes of one sale happen in ONE transaction: if anything fails,
   nothing is saved, so the inventory is never half-updated.

CSV format (one row per medicine per day - a daily total):
    sale_date,medicine_id,quantity_sold
    2026-11-30,MED001,45
"""

import pandas as pd

from database import db
from modules.common import date_to_text, get_today, is_blank, parse_date, parse_whole_number
from modules.inventory import allocate_stock_fefo

REQUIRED_COLUMNS = ["sale_date", "medicine_id", "quantity_sold"]


# ---------------------------------------------------------------------------
# Manual sales
# ---------------------------------------------------------------------------
def validate_manual_sale(sale_date, medicine_id, quantity):
    errors = []
    parsed_date = parse_date(sale_date)
    if parsed_date is None:
        errors.append("Sale date must be a valid date (YYYY-MM-DD).")
    elif parsed_date > get_today():
        errors.append("Sale date cannot be in the future.")
    medicine = db.read_one("SELECT medicine_id FROM medicines WHERE medicine_id = ?", (medicine_id,))
    if medicine is None:
        errors.append(f"Medicine {medicine_id} does not exist.")
    quantity_number = parse_whole_number(quantity)
    if quantity_number is None or quantity_number < 1:
        errors.append("Quantity sold must be a whole number of at least 1.")
    return errors


def add_manual_sale(sale_date, medicine_id, quantity, deduct_stock=True):
    """Record one sale. With deduct_stock=True the units are taken from batches by FEFO.

    Returns (success, message).
    """
    errors = validate_manual_sale(sale_date, medicine_id, quantity)
    if errors:
        return False, " ".join(errors)

    parsed_date = parse_date(sale_date)
    quantity_number = parse_whole_number(quantity)
    connection = db.get_connection()
    try:
        cursor = connection.execute(
            "INSERT INTO sales (sale_date, medicine_id, quantity_sold, source) VALUES (?, ?, ?, 'manual')",
            (date_to_text(parsed_date), medicine_id, quantity_number),
        )
        sales_id = cursor.lastrowid
        allocation_text = "Stock was not changed (history only)."
        if deduct_stock:
            allocation = allocate_stock_fefo(connection, medicine_id, quantity_number, parsed_date)
            parts = []
            for batch_id, units_taken in allocation:
                connection.execute(
                    "INSERT INTO sale_allocations (sales_id, batch_id, quantity) VALUES (?, ?, ?)",
                    (sales_id, batch_id, units_taken),
                )
                batch_number = connection.execute(
                    "SELECT batch_number FROM batches WHERE batch_id = ?", (batch_id,)
                ).fetchone()["batch_number"]
                parts.append(f"{units_taken} from {batch_number}")
            allocation_text = "Stock taken by FEFO: " + ", ".join(parts) + "."
        connection.commit()
    except ValueError as error:
        connection.rollback()  # nothing is saved - not the sale, not the stock change
        return False, f"Sale not saved. {error}"
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return True, f"Sale #{sales_id} saved: {quantity_number} unit(s) of {medicine_id}. {allocation_text}"


def _restore_allocations(connection, sales_id):
    """Give the units of a sale back to the batches they came from. Returns units restored."""
    allocations = connection.execute(
        "SELECT batch_id, quantity FROM sale_allocations WHERE sales_id = ?", (sales_id,)
    ).fetchall()
    restored = 0
    for allocation in allocations:
        connection.execute(
            "UPDATE batches SET quantity_available = quantity_available + ? WHERE batch_id = ?",
            (allocation["quantity"], allocation["batch_id"]),
        )
        restored = restored + allocation["quantity"]
    connection.execute("DELETE FROM sale_allocations WHERE sales_id = ?", (sales_id,))
    return restored, len(allocations) > 0


def get_sale(sales_id):
    row = db.read_one("SELECT * FROM sales WHERE sales_id = ?", (sales_id,))
    if row is None:
        return None
    return dict(row)


def delete_sale(sales_id):
    """Delete a sale. If it had taken stock, the units are returned to their batches first."""
    if get_sale(sales_id) is None:
        return False, f"Sale #{sales_id} was not found."
    connection = db.get_connection()
    try:
        restored, had_allocations = _restore_allocations(connection, sales_id)
        connection.execute("DELETE FROM sales WHERE sales_id = ?", (sales_id,))
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    if had_allocations:
        return True, f"Sale #{sales_id} deleted. {restored} unit(s) were returned to their original batches."
    return True, f"Sale #{sales_id} deleted (it had not changed stock)."


def update_sale(sales_id, new_date, new_quantity):
    """Correct the date and/or quantity of a sale.

    * History-only sale (no allocations): the row is simply corrected.
      Quantity may be 0 here, because daily totals can be 0.
    * Sale that took stock: its units are returned first, then FEFO is run again
      with the new values. If there is not enough stock, nothing changes.
    """
    sale = get_sale(sales_id)
    if sale is None:
        return False, f"Sale #{sales_id} was not found."
    parsed_date = parse_date(new_date)
    quantity_number = parse_whole_number(new_quantity)
    if parsed_date is None:
        return False, "Sale date must be a valid date (YYYY-MM-DD)."
    if parsed_date > get_today():
        return False, "Sale date cannot be in the future."
    if quantity_number is None or quantity_number < 0:
        return False, "Quantity must be a whole number of 0 or more."

    if sale["source"] != "manual" and date_to_text(parsed_date) != sale["sale_date"]:
        clash = db.read_one(
            "SELECT COUNT(*) AS total FROM sales WHERE medicine_id = ? AND sale_date = ? AND sales_id != ?",
            (sale["medicine_id"], date_to_text(parsed_date), sales_id),
        )
        if clash["total"] > 0:
            return False, "Another sales record already exists for this medicine on that date."

    connection = db.get_connection()
    try:
        restored, had_allocations = _restore_allocations(connection, sales_id)
        if had_allocations and quantity_number < 1:
            raise ValueError("A sale that took stock must have a quantity of at least 1. Delete it instead.")
        connection.execute(
            "UPDATE sales SET sale_date = ?, quantity_sold = ? WHERE sales_id = ?",
            (date_to_text(parsed_date), quantity_number, sales_id),
        )
        if had_allocations:
            allocation = allocate_stock_fefo(connection, sale["medicine_id"], quantity_number, parsed_date)
            for batch_id, units_taken in allocation:
                connection.execute(
                    "INSERT INTO sale_allocations (sales_id, batch_id, quantity) VALUES (?, ?, ?)",
                    (sales_id, batch_id, units_taken),
                )
        connection.commit()
    except ValueError as error:
        connection.rollback()
        return False, f"Sale not changed. {error}"
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    if had_allocations:
        return True, f"Sale #{sales_id} corrected and stock re-allocated with FEFO."
    return True, f"Sale #{sales_id} corrected."


def get_sales(medicine_id=None, start_date=None, end_date=None, source=None):
    """Sales history with optional filters (medicine, date range, source)."""
    sql = (
        "SELECT s.sales_id, s.sale_date, s.medicine_id, m.medicine_name, s.quantity_sold, s.source, "
        "(SELECT COUNT(*) FROM sale_allocations a WHERE a.sales_id = s.sales_id) AS batches_used "
        "FROM sales s JOIN medicines m ON m.medicine_id = s.medicine_id WHERE 1 = 1"
    )
    params = []
    if medicine_id:
        sql = sql + " AND s.medicine_id = ?"
        params.append(medicine_id)
    if start_date:
        sql = sql + " AND s.sale_date >= ?"
        params.append(date_to_text(start_date))
    if end_date:
        sql = sql + " AND s.sale_date <= ?"
        params.append(date_to_text(end_date))
    if source:
        sql = sql + " AND s.source = ?"
        params.append(source)
    sql = sql + " ORDER BY s.sale_date DESC, s.sales_id DESC"
    return db.read_table(sql, tuple(params))


def get_sale_allocations(sales_id):
    return db.read_table(
        "SELECT a.batch_id, b.batch_number, b.expiry_date, a.quantity FROM sale_allocations a "
        "JOIN batches b ON b.batch_id = a.batch_id WHERE a.sales_id = ?",
        (sales_id,),
    )


# ---------------------------------------------------------------------------
# CSV import
# ---------------------------------------------------------------------------
def read_csv_file(uploaded_file):
    """Read a CSV into a DataFrame of text. Returns (DataFrame or None, error message)."""
    try:
        table = pd.read_csv(uploaded_file, dtype=str, keep_default_na=False)
    except Exception as error:
        return None, f"The file could not be read as CSV: {error}"
    return table, ""


def validate_sales_csv(table, today=None):
    """Check every row of an uploaded sales CSV.

    Returns (valid_rows, rejected_rows, problem):
        valid_rows    - DataFrame of rows that can be imported
        rejected_rows - DataFrame with the CSV line number, the row values and the exact reason
        problem       - a file-level error (e.g. missing column); empty text if none
    Nothing is thrown away silently: every row is either valid or listed as rejected.
    """
    if today is None:
        today = get_today()
    empty = pd.DataFrame()
    table = table.copy()
    table.columns = [str(column).strip().lower() for column in table.columns]

    missing_columns = [column for column in REQUIRED_COLUMNS if column not in table.columns]
    if missing_columns:
        return empty, empty, (
            "Missing required column(s): " + ", ".join(missing_columns)
            + ". The file must have the columns sale_date, medicine_id, quantity_sold."
        )
    if len(table) == 0:
        return empty, empty, "The file has no data rows."

    known_medicines = set(db.read_table("SELECT medicine_id FROM medicines")["medicine_id"])

    # Every (medicine, date) pair that already has sales in the database, read once.
    existing_pairs = set()
    existing_table = db.read_table("SELECT DISTINCT medicine_id, sale_date FROM sales")
    for _, existing_row in existing_table.iterrows():
        existing_pairs.add((existing_row["medicine_id"], existing_row["sale_date"]))

    # Count how often each (medicine, date) pair appears in the file.
    pair_lines = {}
    for position, row in table.iterrows():
        line_number = position + 2  # line 1 is the header
        pair = (str(row["medicine_id"]).strip().upper(), str(row["sale_date"]).strip())
        pair_lines.setdefault(pair, []).append(line_number)

    valid_rows = []
    rejected_rows = []
    for position, row in table.iterrows():
        line_number = position + 2
        date_text = str(row["sale_date"]).strip()
        medicine_id = str(row["medicine_id"]).strip().upper()
        quantity_text = str(row["quantity_sold"]).strip()
        reasons = []

        if is_blank(date_text):
            reasons.append("sale_date is missing")
        if is_blank(medicine_id):
            reasons.append("medicine_id is missing")
        if is_blank(quantity_text):
            reasons.append("quantity_sold is missing")

        parsed_date = None
        if not is_blank(date_text):
            parsed_date = parse_date(date_text)
            if parsed_date is None:
                reasons.append(f"sale_date '{date_text}' is not a valid YYYY-MM-DD date")
            elif parsed_date > today:
                reasons.append(f"sale_date {date_text} is in the future")

        if not is_blank(medicine_id) and medicine_id not in known_medicines:
            reasons.append(f"medicine_id '{medicine_id}' does not exist in the medicine list")

        quantity = None
        if not is_blank(quantity_text):
            quantity = parse_whole_number(quantity_text)
            if quantity is None:
                reasons.append(f"quantity_sold '{quantity_text}' is not a whole number")
            elif quantity < 0:
                reasons.append(f"quantity_sold {quantity} is negative")

        lines_with_same_pair = pair_lines[(medicine_id, date_text)]
        if len(lines_with_same_pair) > 1 and not is_blank(medicine_id) and not is_blank(date_text):
            other_lines = [str(line) for line in lines_with_same_pair if line != line_number]
            reasons.append(
                f"duplicate: {medicine_id} on {date_text} also appears on line(s) {', '.join(other_lines)} "
                f"(only one daily total per medicine per day is allowed)"
            )

        if parsed_date is not None and medicine_id in known_medicines:
            if (medicine_id, date_to_text(parsed_date)) in existing_pairs:
                reasons.append(f"duplicate: sales for {medicine_id} on {date_text} already exist in the database")

        if reasons:
            rejected_rows.append(
                {
                    "csv_line": line_number,
                    "sale_date": date_text,
                    "medicine_id": medicine_id,
                    "quantity_sold": quantity_text,
                    "reason": "; ".join(reasons),
                }
            )
        else:
            valid_rows.append(
                {"sale_date": date_to_text(parsed_date), "medicine_id": medicine_id, "quantity_sold": quantity}
            )

    return pd.DataFrame(valid_rows), pd.DataFrame(rejected_rows), ""


def import_valid_rows(valid_rows):
    """Save the valid rows as history (source = 'csv_import'). Stock is NOT changed."""
    if len(valid_rows) == 0:
        return 0
    rows = []
    for _, row in valid_rows.iterrows():
        rows.append((row["sale_date"], row["medicine_id"], int(row["quantity_sold"]), "csv_import"))
    connection = db.get_connection()
    try:
        connection.executemany(
            "INSERT INTO sales (sale_date, medicine_id, quantity_sold, source) VALUES (?, ?, ?, ?)", rows
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return len(rows)


def make_csv_template():
    """A small example file the user can download to see the expected format."""
    return pd.DataFrame(
        {
            "sale_date": ["2026-11-01", "2026-11-01", "2026-11-02"],
            "medicine_id": ["MED001", "MED002", "MED001"],
            "quantity_sold": [45, 12, 38],
        }
    )
