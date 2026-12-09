"""
ml/preprocessing.py - turns raw sales rows into a clean DAILY series for the AI models.

Documented rules (SRS FR-03: nothing is replaced silently):
 1. Several sales rows for the same medicine on the same day are ADDED together
    (e.g. two manual sales of 3 and 5 units on one day -> 8 units that day).
 2. Between a medicine's first and last sales date, a day with NO record counts
    as 0 units sold. The number of such filled days is reported to the user.
 3. Missing or invalid values cannot reach this step: the database and the CSV
    import already reject rows with a missing date, medicine or quantity.
 4. Only past data is used. Nothing from the future is added.
 5. The LONGEST gap (run of days without any record) is reported. A long gap,
    e.g. after importing one old row far before the rest of the history, means
    many days are counted as 0 - the user is warned so they can check the data.
"""

LONG_GAP_DAYS = 30  # warn when more than this many days in a row have no record

import pandas as pd

from database import db


def get_sales_records(medicine_id):
    """Read all sales rows of one medicine from the database."""
    return db.read_table(
        "SELECT sale_date, quantity_sold FROM sales WHERE medicine_id = ? ORDER BY sale_date",
        (medicine_id,),
    )


def make_daily_series(sales_records):
    """Turn sales rows into one row per day (rules 1 and 2 above).

    Returns (daily, info):
        daily - DataFrame with columns 'date' (datetime.date) and 'quantity'
        info  - dictionary describing what preprocessing did
    """
    info = {
        "raw_rows": len(sales_records),
        "days_with_records": 0,
        "days_with_several_rows": 0,
        "zero_filled_days": 0,
        "longest_gap_days": 0,
        "total_days": 0,
        "start_date": None,
        "end_date": None,
    }
    if len(sales_records) == 0:
        return pd.DataFrame(columns=["date", "quantity"]), info

    records = sales_records.copy()
    records["sale_date"] = pd.to_datetime(records["sale_date"], format="%Y-%m-%d")

    # Rule 1: add up several rows on the same day.
    rows_per_day = records.groupby("sale_date")["quantity_sold"].count()
    daily_totals = records.groupby("sale_date")["quantity_sold"].sum()

    # Rule 2: make a full calendar from the first to the last date; missing days = 0.
    all_days = pd.date_range(daily_totals.index.min(), daily_totals.index.max(), freq="D")
    daily_totals = daily_totals.reindex(all_days, fill_value=0)

    daily = pd.DataFrame(
        {
            "date": [timestamp.date() for timestamp in daily_totals.index],
            "quantity": daily_totals.values.astype(float),
        }
    )

    info["days_with_records"] = int(len(rows_per_day))
    info["days_with_several_rows"] = int((rows_per_day > 1).sum())
    info["total_days"] = int(len(daily))
    info["zero_filled_days"] = int(len(daily) - len(rows_per_day))

    # Rule 5: longest run of days with no record (difference between recorded dates minus 1).
    recorded_dates = pd.Series(rows_per_day.index).sort_values()
    gaps = recorded_dates.diff().dt.days - 1
    info["longest_gap_days"] = int(gaps.max()) if len(recorded_dates) > 1 else 0
    info["start_date"] = daily["date"].iloc[0]
    info["end_date"] = daily["date"].iloc[-1]
    return daily, info


def get_daily_sales(medicine_id):
    """Daily series for one medicine, straight from the database."""
    return make_daily_series(get_sales_records(medicine_id))


def get_holiday_set():
    """All holiday dates from the editable calendar, as a set of 'YYYY-MM-DD' texts."""
    holidays = db.read_table("SELECT holiday_date FROM holidays")
    return set(holidays["holiday_date"])


def data_quality_summary():
    """One row per medicine describing its sales history (for the Data page)."""
    medicines = db.read_table("SELECT medicine_id, medicine_name FROM medicines ORDER BY medicine_id")
    rows = []
    for _, medicine in medicines.iterrows():
        daily, info = get_daily_sales(medicine["medicine_id"])
        rows.append(
            {
                "medicine_id": medicine["medicine_id"],
                "medicine_name": medicine["medicine_name"],
                "sales_rows": info["raw_rows"],
                "first_date": info["start_date"],
                "last_date": info["end_date"],
                "days_in_history": info["total_days"],
                "days_with_several_rows_added": info["days_with_several_rows"],
                "days_filled_with_zero": info["zero_filled_days"],
                "longest_gap_days": info["longest_gap_days"],
                "warning": "Long gap - check data" if info["longest_gap_days"] > LONG_GAP_DAYS else "",
            }
        )
    return pd.DataFrame(rows)
