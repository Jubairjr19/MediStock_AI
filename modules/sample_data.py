"""
modules/sample_data.py - creates and loads the FICTIONAL demonstration data.

IMPORTANT: every number made here is invented for demonstration.
It is NOT real pharmacy data and must never be presented as real sales.

How the fictional daily sales are made (one medicine, one day):

    expected = base_demand
               x weekday_factor   (Friday/Saturday are the weekend in Bangladesh -> fewer sales)
               x season_factor    (e.g. ORS sells more in summer/monsoon)
               x holiday_factor   (0.7 on a holiday - many shops close early)
               x trend_factor     (slow 10% growth over two years)

    quantity_sold = a random whole number around "expected" (Poisson distribution)

The random generator uses a fixed seed (42), so the same end date always
produces exactly the same file -> the data is reproducible.

The history always ends YESTERDAY, so forecasts start today and match the
expiry dates of the sample batches (which are also set relative to today).
"""

from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from database import db
from modules.common import date_to_text, get_today
from ml.features import get_season

DATA_FOLDER = Path(__file__).resolve().parent.parent / "data"
HISTORY_DAYS = 730  # two years
RANDOM_SEED = 42

# ---------------------------------------------------------------------------
# Fictional medicine list. Generic names only - no brands, no dosage advice.
# season factors are in the order: Winter, Summer, Monsoon, Autumn
# ---------------------------------------------------------------------------
SAMPLE_MEDICINES = [
    # id, name, category, lead time, safety stock, price (BDT), base demand, season factors
    ("MED001", "Paracetamol 500mg Tablet (strip)", "Analgesic", 3, 100, 12.0, 42, (1.2, 1.0, 1.2, 1.0)),
    ("MED002", "Oral Rehydration Salts (sachet)", "Electrolyte", 5, 50, 6.0, 18, (0.6, 1.4, 1.5, 0.9)),
    ("MED003", "Cetirizine 10mg Tablet (strip)", "Antihistamine", 4, 60, 30.0, 14, (1.1, 1.4, 0.9, 1.0)),
    ("MED004", "Omeprazole 20mg Capsule (strip)", "Antacid", 5, 60, 50.0, 20, (1.0, 1.0, 1.0, 1.0)),
    ("MED005", "Amoxicillin 500mg Capsule (strip)", "Antibiotic", 7, 40, 90.0, 12, (1.2, 0.9, 1.2, 1.0)),
    ("MED006", "Metformin 500mg Tablet (strip)", "Antidiabetic", 5, 80, 45.0, 30, (1.0, 1.0, 1.0, 1.0)),
    ("MED007", "Salbutamol Inhaler", "Respiratory", 10, 15, 250.0, 5, (1.5, 0.9, 0.9, 1.1)),
    ("MED008", "Cough Syrup 100ml (bottle)", "Respiratory", 6, 40, 85.0, 10, (1.7, 0.8, 1.0, 1.1)),
    ("MED009", "Vitamin D3 1000 IU Tablet (strip)", "Supplement", 7, 10, 120.0, 4, (1.0, 1.0, 1.0, 1.0)),
]

# MED009 is a "new" medicine with only 40 days of history.
# It shows how the app handles a medicine with too little data for AI training.
SHORT_HISTORY_MEDICINES = {"MED009": 40}

# Friday = 4, Saturday = 5 in Python (Monday = 0)
WEEKDAY_FACTORS = {0: 1.05, 1: 1.0, 2: 1.0, 3: 1.05, 4: 0.75, 5: 0.9, 6: 1.1}
HOLIDAY_FACTOR = 0.7
SEASON_ORDER = ["Winter", "Summer", "Monsoon", "Autumn"]

# Fictional batches. Expiry = today + expiry_offset days (negative = already expired).
# These are chosen so the demo shows every status: OK, near-expiry, expired,
# stock at risk of expiring, low-stock alert, reorder alert and "no forecast".
SAMPLE_BATCHES = [
    # medicine, batch number, quantity, expiry offset (days), entry offset (days before today)
    ("MED001", "PCM-A01", 120, 60, 40),
    ("MED001", "PCM-A02", 80, 300, 10),
    ("MED002", "ORS-B00", 50, -5, 200),
    ("MED002", "ORS-B01", 600, 20, 90),
    ("MED002", "ORS-B02", 200, 400, 15),
    ("MED003", "CTZ-C01", 30, 5, 120),
    ("MED003", "CTZ-C02", 20, 180, 20),
    ("MED004", "OMP-D01", 1000, 365, 30),
    ("MED005", "AMX-E01", 200, 12, 150),
    ("MED005", "AMX-E02", 300, 250, 25),
    ("MED006", "MTF-F00", 100, -30, 300),
    ("MED006", "MTF-F01", 900, 500, 12),
    ("MED007", "SAL-G01", 40, 25, 60),
    ("MED008", "CSY-H01", 500, 90, 45),
    ("MED009", "VTD-I01", 100, 400, 35),
]


def load_holiday_set_from_file():
    """Read data/holidays.csv and return a set of holiday date texts."""
    holidays = pd.read_csv(DATA_FOLDER / "holidays.csv", dtype=str)
    return set(holidays["holiday_date"].str.strip())


def make_medicines_table():
    """Return the fictional medicines as a DataFrame."""
    rows = []
    for medicine in SAMPLE_MEDICINES:
        rows.append(
            {
                "medicine_id": medicine[0],
                "medicine_name": medicine[1],
                "category": medicine[2],
                "supplier_lead_time_days": medicine[3],
                "safety_stock_units": medicine[4],
                "unit_price": medicine[5],
                "notes": "FICTIONAL sample medicine for demonstration",
            }
        )
    return pd.DataFrame(rows)


def make_sales_table(end_date, holiday_set):
    """Create two years of fictional daily sales ending on end_date (inclusive)."""
    random_generator = np.random.default_rng(RANDOM_SEED)
    start_date = end_date - timedelta(days=HISTORY_DAYS - 1)
    rows = []

    for medicine in SAMPLE_MEDICINES:
        medicine_id = medicine[0]
        base_demand = medicine[6]
        season_factors = medicine[7]

        # A "new" medicine only has its last few days of history.
        first_date = start_date
        if medicine_id in SHORT_HISTORY_MEDICINES:
            first_date = end_date - timedelta(days=SHORT_HISTORY_MEDICINES[medicine_id] - 1)

        current_date = start_date
        day_number = 0
        while current_date <= end_date:
            # The random number is always drawn so every medicine stays reproducible.
            weekday_factor = WEEKDAY_FACTORS[current_date.weekday()]
            season_name = get_season(current_date.month)
            season_factor = season_factors[SEASON_ORDER.index(season_name)]
            holiday_factor = HOLIDAY_FACTOR if date_to_text(current_date) in holiday_set else 1.0
            trend_factor = 1.0 + 0.10 * day_number / HISTORY_DAYS

            expected = base_demand * weekday_factor * season_factor * holiday_factor * trend_factor
            quantity = int(random_generator.poisson(expected))

            if current_date >= first_date:
                rows.append(
                    {
                        "sale_date": date_to_text(current_date),
                        "medicine_id": medicine_id,
                        "quantity_sold": quantity,
                    }
                )
            current_date = current_date + timedelta(days=1)
            day_number = day_number + 1

    return pd.DataFrame(rows)


def make_batches_table(today):
    """Create the fictional batches with dates relative to today."""
    rows = []
    for batch in SAMPLE_BATCHES:
        rows.append(
            {
                "medicine_id": batch[0],
                "batch_number": batch[1],
                "quantity_available": batch[2],
                "expiry_date": date_to_text(today + timedelta(days=batch[3])),
                "stock_entry_date": date_to_text(today - timedelta(days=batch[4])),
            }
        )
    return pd.DataFrame(rows)


def generate_sample_files(today=None):
    """Write sample_medicines.csv, sample_sales.csv and sample_batches.csv to data/.

    The sales history ends yesterday (today - 1 day).
    Returns the three DataFrames.
    """
    if today is None:
        today = get_today()
    end_date = today - timedelta(days=1)
    holiday_set = load_holiday_set_from_file()

    medicines = make_medicines_table()
    sales = make_sales_table(end_date, holiday_set)
    batches = make_batches_table(today)

    medicines.to_csv(DATA_FOLDER / "sample_medicines.csv", index=False)
    sales.to_csv(DATA_FOLDER / "sample_sales.csv", index=False)
    batches.to_csv(DATA_FOLDER / "sample_batches.csv", index=False)
    return medicines, sales, batches


def load_sample_data(today=None):
    """Reset the database and fill it with fresh fictional sample data.

    Steps:
      1. delete all existing rows
      2. regenerate the sample CSV files (history ends yesterday)
      3. insert medicines, holidays, sales (source = 'sample') and batches
    Everything is inserted in ONE transaction: either all of it is saved or none.
    Returns a short summary dictionary.
    """
    db.initialize_database()
    medicines, sales, batches = generate_sample_files(today)
    holidays = pd.read_csv(DATA_FOLDER / "holidays.csv", dtype=str)

    db.clear_all_data()
    connection = db.get_connection()
    try:
        for _, row in medicines.iterrows():
            connection.execute(
                "INSERT INTO medicines (medicine_id, medicine_name, category, supplier_lead_time_days, "
                "safety_stock_units, unit_price, notes) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    row["medicine_id"],
                    row["medicine_name"],
                    row["category"],
                    int(row["supplier_lead_time_days"]),
                    int(row["safety_stock_units"]),
                    float(row["unit_price"]),
                    row["notes"],
                ),
            )
        for _, row in holidays.iterrows():
            connection.execute(
                "INSERT INTO holidays (holiday_date, holiday_name) VALUES (?, ?)",
                (row["holiday_date"].strip(), row["holiday_name"].strip()),
            )
        sales_rows = []
        for _, row in sales.iterrows():
            sales_rows.append((row["sale_date"], row["medicine_id"], int(row["quantity_sold"]), "sample"))
        connection.executemany(
            "INSERT INTO sales (sale_date, medicine_id, quantity_sold, source) VALUES (?, ?, ?, ?)",
            sales_rows,
        )
        for _, row in batches.iterrows():
            connection.execute(
                "INSERT INTO batches (medicine_id, batch_number, quantity_available, stock_entry_date, expiry_date) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    row["medicine_id"],
                    row["batch_number"],
                    int(row["quantity_available"]),
                    row["stock_entry_date"],
                    row["expiry_date"],
                ),
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    return {
        "medicines": len(medicines),
        "sales_rows": len(sales),
        "batches": len(batches),
        "holidays": len(holidays),
        "history_start": sales["sale_date"].min(),
        "history_end": sales["sale_date"].max(),
    }


def is_sample_data_in_use():
    """True if the database contains fictional sample sales."""
    row = db.read_one("SELECT COUNT(*) AS total FROM sales WHERE source = 'sample'")
    return row["total"] > 0
