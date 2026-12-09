"""
modules/inventory.py - batch-wise stock and FEFO allocation (SRS FR-07, BR-05).

A BATCH is a group of units of one medicine that share one expiry date.
Stock is never stored as one total number; it is the sum of the batches.

FEFO = First Expiry, First Out:
    when units leave the shelf, take them from the batch that expires FIRST.
Example: Batch A (expires 10 Jan, 30 units), Batch B (expires 1 Mar, 50 units).
         A sale of 40 units takes 30 from A and 10 from B.

EXPIRED RULE (approved, conservative):
    a batch is expired ON and AFTER its expiry date. Expired units are never sold
    and never counted as usable stock.
"""

import sqlite3

import pandas as pd

from database import db
from modules.common import date_to_text, get_today, is_blank, parse_date, parse_whole_number


def is_expired(expiry_date, on_date):
    """True if a batch with this expiry date cannot be sold on on_date."""
    return expiry_date <= on_date


def validate_batch(batch_number, quantity, expiry_date, stock_entry_date, minimum_quantity):
    """Check batch fields. Returns a list of errors (empty = valid)."""
    errors = []
    if is_blank(batch_number):
        errors.append("Batch number is required.")
    quantity_number = parse_whole_number(quantity)
    if quantity_number is None or quantity_number < minimum_quantity:
        errors.append(f"Quantity must be a whole number of at least {minimum_quantity}.")
    expiry = parse_date(expiry_date)
    if expiry is None:
        errors.append("Expiry date is required and must be a valid date (YYYY-MM-DD).")
    if not is_blank(stock_entry_date):
        entry = parse_date(stock_entry_date)
        if entry is None:
            errors.append("Stock entry date must be a valid date (YYYY-MM-DD).")
        elif entry > get_today():
            errors.append("Stock entry date cannot be in the future.")
        elif expiry is not None and expiry <= entry:
            errors.append("Expiry date must be after the stock entry date.")
    return errors


def _entry_date_text(stock_entry_date):
    if is_blank(stock_entry_date):
        return None
    return date_to_text(parse_date(stock_entry_date))


def add_batch(medicine_id, batch_number, quantity, expiry_date, stock_entry_date=None):
    """Add a new stock batch."""
    medicine = db.read_one("SELECT medicine_id FROM medicines WHERE medicine_id = ?", (medicine_id,))
    if medicine is None:
        return False, f"Medicine {medicine_id} does not exist. Add the medicine first."
    errors = validate_batch(batch_number, quantity, expiry_date, stock_entry_date, minimum_quantity=1)
    if errors:
        return False, " ".join(errors)
    expiry = parse_date(expiry_date)
    try:
        db.run_sql(
            "INSERT INTO batches (medicine_id, batch_number, quantity_available, stock_entry_date, expiry_date) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                medicine_id,
                str(batch_number).strip(),
                parse_whole_number(quantity),
                _entry_date_text(stock_entry_date),
                date_to_text(expiry),
            ),
        )
    except sqlite3.IntegrityError:
        return False, f"Batch number {str(batch_number).strip()} already exists for {medicine_id}."
    message = f"Batch {str(batch_number).strip()} added."
    if is_expired(expiry, get_today()):
        message = message + " Warning: this batch is already expired, so it will NOT count as usable stock."
    return True, message


def update_batch(batch_id, batch_number, quantity, expiry_date, stock_entry_date=None):
    """Correct a batch (quantity may be set to 0, e.g. after disposing expired stock)."""
    batch = get_batch(batch_id)
    if batch is None:
        return False, f"Batch {batch_id} was not found."
    errors = validate_batch(batch_number, quantity, expiry_date, stock_entry_date, minimum_quantity=0)
    if errors:
        return False, " ".join(errors)
    try:
        db.run_sql(
            "UPDATE batches SET batch_number = ?, quantity_available = ?, stock_entry_date = ?, expiry_date = ? "
            "WHERE batch_id = ?",
            (
                str(batch_number).strip(),
                parse_whole_number(quantity),
                _entry_date_text(stock_entry_date),
                date_to_text(parse_date(expiry_date)),
                batch_id,
            ),
        )
    except sqlite3.IntegrityError:
        return False, f"Batch number {str(batch_number).strip()} already exists for this medicine."
    return True, f"Batch {str(batch_number).strip()} updated."


def delete_batch(batch_id):
    """Delete a batch, unless a recorded sale took units from it (that history must stay)."""
    batch = get_batch(batch_id)
    if batch is None:
        return False, f"Batch {batch_id} was not found."
    used = db.read_one("SELECT COUNT(*) AS total FROM sale_allocations WHERE batch_id = ?", (batch_id,))
    if used["total"] > 0:
        return False, (
            f"Deletion blocked: {used['total']} recorded sale(s) took units from batch "
            f"{batch['batch_number']}. Set its quantity to 0 instead, or delete those sales first."
        )
    db.run_sql("DELETE FROM batches WHERE batch_id = ?", (batch_id,))
    return True, f"Batch {batch['batch_number']} deleted."


def get_batch(batch_id):
    row = db.read_one("SELECT * FROM batches WHERE batch_id = ?", (batch_id,))
    if row is None:
        return None
    return dict(row)


def get_batches(medicine_id=None, today=None):
    """All batches (optionally of one medicine) with days left and a status column."""
    if today is None:
        today = get_today()
    sql = (
        "SELECT b.batch_id, b.medicine_id, m.medicine_name, b.batch_number, b.quantity_available, "
        "b.stock_entry_date, b.expiry_date FROM batches b JOIN medicines m ON m.medicine_id = b.medicine_id"
    )
    params = ()
    if medicine_id:
        sql = sql + " WHERE b.medicine_id = ?"
        params = (medicine_id,)
    sql = sql + " ORDER BY b.medicine_id, b.expiry_date, b.batch_id"
    batches = db.read_table(sql, params)

    days_left = []
    statuses = []
    for expiry_text in batches["expiry_date"]:
        expiry = parse_date(expiry_text)
        days = (expiry - today).days
        days_left.append(days)
        statuses.append("Expired" if is_expired(expiry, today) else "Not expired")
    batches["days_until_expiry"] = days_left
    batches["status"] = statuses
    return batches


def get_stock_summary(today=None):
    """Total stock per medicine: recorded, expired and non-expired units."""
    if today is None:
        today = get_today()
    medicines = db.read_table("SELECT medicine_id, medicine_name FROM medicines ORDER BY medicine_id")
    batches = get_batches(today=today)
    rows = []
    for _, medicine in medicines.iterrows():
        own = batches[batches["medicine_id"] == medicine["medicine_id"]]
        expired = own[own["status"] == "Expired"]
        rows.append(
            {
                "medicine_id": medicine["medicine_id"],
                "medicine_name": medicine["medicine_name"],
                "number_of_batches": len(own),
                "total_recorded_units": int(own["quantity_available"].sum()),
                "expired_units": int(expired["quantity_available"].sum()),
                "non_expired_units": int(own["quantity_available"].sum() - expired["quantity_available"].sum()),
            }
        )
    return pd.DataFrame(rows)


def plan_fefo_allocation(batches, quantity_needed):
    """Decide which batches give units for a sale, earliest expiry first (pure calculation).

    batches : list of dictionaries with batch_id, quantity_available, expiry_date (date),
              containing only batches that may be sold (not expired, quantity > 0)
    Returns a list of (batch_id, units_taken).
    Raises ValueError if there is not enough stock in total.

    Example: batches A(30 units, expires first) and B(50 units); need 40
             -> [(A, 30), (B, 10)]
    """
    total_available = 0
    for batch in batches:
        total_available = total_available + batch["quantity_available"]
    if quantity_needed > total_available:
        raise ValueError(
            f"Not enough usable (non-expired) stock: {quantity_needed} units requested, "
            f"only {total_available} available."
        )

    sorted_batches = sorted(batches, key=lambda batch: (batch["expiry_date"], batch["batch_id"]))
    allocation = []
    still_needed = quantity_needed
    for batch in sorted_batches:
        if still_needed == 0:
            break
        units_taken = min(batch["quantity_available"], still_needed)
        if units_taken > 0:
            allocation.append((batch["batch_id"], units_taken))
            still_needed = still_needed - units_taken
    return allocation


def allocate_stock_fefo(connection, medicine_id, quantity_needed, sale_date):
    """Take units from batches with FEFO inside an open database transaction.

    Only batches that are NOT expired on the sale date are used.
    The caller commits or rolls back the transaction.
    Returns the allocation list [(batch_id, units_taken), ...].
    """
    rows = connection.execute(
        "SELECT batch_id, quantity_available, expiry_date FROM batches "
        "WHERE medicine_id = ? AND quantity_available > 0 AND expiry_date > ?",
        (medicine_id, date_to_text(sale_date)),
    ).fetchall()
    batches = []
    for row in rows:
        batches.append(
            {
                "batch_id": row["batch_id"],
                "quantity_available": row["quantity_available"],
                "expiry_date": parse_date(row["expiry_date"]),
            }
        )
    allocation = plan_fefo_allocation(batches, quantity_needed)
    for batch_id, units_taken in allocation:
        connection.execute(
            "UPDATE batches SET quantity_available = quantity_available - ? WHERE batch_id = ?",
            (units_taken, batch_id),
        )
    return allocation
