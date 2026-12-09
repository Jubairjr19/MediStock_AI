"""
modules/expiry.py - expiry warnings and EXPIRY-AWARE USABLE STOCK (SRS FR-08, FR-09, BR-04).

1) Expiry status of a batch (warning period chosen by the user: 7, 15 or 30 days)
     Expired      : expiry date is today or earlier  -> never usable
     Near expiry  : expires within the warning period (1..N days left)
     OK           : expires later

2) Expiry-aware usable stock - "how much of our stock can REALLY be sold before it expires?"

   Not every unit on the shelf is useful. If a batch expires in 5 days but we only
   expect to sell 50 units in 5 days, a 100-unit batch leaves 50 units AT RISK.

   Method (FEFO simulation, using the saved AI forecast):
     - Ignore expired batches (they count as expired, not usable).
     - Sort the other batches by expiry date (earliest first = FEFO).
     - served = forecast demand already given to earlier batches (starts at 0).
     - For each batch:
           demand_before_expiry = forecast demand from today up to the day BEFORE expiry
           demand_left          = demand_before_expiry - served   (never below 0)
           sellable             = smaller of (batch quantity, demand_left), rounded down
           at_risk              = batch quantity - sellable
           served               = served + sellable
     - Usable stock = total sellable. Subtracting "served" stops the same forecast
       demand from being counted twice for two batches.

   Worked example (forecast 10 units every day):
     Batch A: 100 units, expires in 5 days  -> demand before expiry = 10 x 5 = 50
              sellable = min(100, 50 - 0) = 50, at risk = 50, served = 50
     Batch B: 200 units, expires in 30 days -> demand before expiry = 10 x 30 = 300
              sellable = min(200, 300 - 50) = 200, at risk = 0, served = 250
     Non-expired stock = 300, usable = 250, at risk = 50.

   Assumptions (also shown on screen):
     * today counts as a full selling day
     * days 1-30 use the daily AI forecast; after day 30 the average forecast per day
       is used as a flat rate (the forecast only covers 30 days)
     * future deliveries, returns and damage are not included
     * this is an ESTIMATE - real sales can be higher or lower than forecast
"""

import math

import pandas as pd

from database import db
from ml.forecasting import get_latest_forecast, make_forecast_lookup, total_demand
from modules.common import get_today, parse_date
from modules.inventory import get_batches, is_expired

WARNING_PERIODS = [7, 15, 30]


def classify_expiry(expiry_date, today, warning_days):
    """Return 'Expired', 'Near expiry' or 'OK' for one batch."""
    if is_expired(expiry_date, today):
        return "Expired"
    days_left = (expiry_date - today).days
    if days_left <= warning_days:
        return "Near expiry"
    return "OK"


def get_expiry_report(warning_days, today=None):
    """All batches that still hold units, with days left and expiry status."""
    if today is None:
        today = get_today()
    batches = get_batches(today=today)
    batches = batches[batches["quantity_available"] > 0].copy()
    statuses = []
    for expiry_text in batches["expiry_date"]:
        statuses.append(classify_expiry(parse_date(expiry_text), today, warning_days))
    batches["expiry_status"] = statuses
    return batches[
        ["medicine_id", "medicine_name", "batch_number", "quantity_available", "expiry_date",
         "days_until_expiry", "expiry_status"]
    ].reset_index(drop=True)


def calculate_expiry_aware_stock(batches, forecast_lookup, today):
    """The FEFO simulation described at the top of this file (pure calculation).

    batches         : list of dictionaries with batch_number, quantity_available, expiry_date (date)
    forecast_lookup : dictionary {date: forecast units}
    today           : the date the calculation starts
    Returns (detail DataFrame, summary dictionary).
    """
    detail_rows = []
    summary = {
        "recorded_units": 0,
        "expired_units": 0,
        "non_expired_units": 0,
        "usable_units": 0,
        "at_risk_units": 0,
    }

    active_batches = []
    for batch in batches:
        quantity = int(batch["quantity_available"])
        summary["recorded_units"] = summary["recorded_units"] + quantity
        if is_expired(batch["expiry_date"], today):
            summary["expired_units"] = summary["expired_units"] + quantity
            detail_rows.append(
                {
                    "batch_number": batch["batch_number"],
                    "expiry_date": batch["expiry_date"],
                    "quantity": quantity,
                    "days_until_expiry": (batch["expiry_date"] - today).days,
                    "forecast_demand_before_expiry": 0.0,
                    "demand_left_for_this_batch": 0.0,
                    "expected_sellable": 0,
                    "at_risk": 0,
                    "result": "Expired - not usable",
                }
            )
        else:
            active_batches.append(batch)

    active_batches = sorted(active_batches, key=lambda batch: batch["expiry_date"])  # FEFO order
    served = 0
    for batch in active_batches:
        quantity = int(batch["quantity_available"])
        days_before_expiry = (batch["expiry_date"] - today).days
        demand_before_expiry = total_demand(forecast_lookup, today, days_before_expiry)
        demand_left = max(0.0, demand_before_expiry - served)
        sellable = min(quantity, math.floor(demand_left + 1e-9))
        at_risk = quantity - sellable
        served = served + sellable

        summary["non_expired_units"] = summary["non_expired_units"] + quantity
        summary["usable_units"] = summary["usable_units"] + sellable
        summary["at_risk_units"] = summary["at_risk_units"] + at_risk
        detail_rows.append(
            {
                "batch_number": batch["batch_number"],
                "expiry_date": batch["expiry_date"],
                "quantity": quantity,
                "days_until_expiry": days_before_expiry,
                "forecast_demand_before_expiry": round(demand_before_expiry, 1),
                "demand_left_for_this_batch": round(demand_left, 1),
                "expected_sellable": sellable,
                "at_risk": at_risk,
                "result": "At risk of expiring unsold" if at_risk > 0 else "Expected to sell in time",
            }
        )
    return pd.DataFrame(detail_rows), summary


def get_expiry_aware_stock_for_medicine(medicine_id, today=None):
    """Expiry-aware stock of one medicine using its latest saved forecast.

    Returns a dictionary with ok (True/False), message, detail, summary and run.
    If no forecast exists the result is NOT invented: ok is False and the message says why.
    """
    if today is None:
        today = get_today()
    batches_table = get_batches(medicine_id=medicine_id, today=today)
    batches_table = batches_table[batches_table["quantity_available"] > 0]
    batches = []
    for _, row in batches_table.iterrows():
        batches.append(
            {
                "batch_number": row["batch_number"],
                "quantity_available": int(row["quantity_available"]),
                "expiry_date": parse_date(row["expiry_date"]),
            }
        )

    run, forecast_table = get_latest_forecast(medicine_id)
    result = {"ok": False, "message": "", "detail": pd.DataFrame(), "summary": None, "run": run,
              "batches": batches}
    if run is None:
        result["message"] = (
            "No AI forecast saved for this medicine, so expiry-aware usable stock cannot be estimated. "
            "Train the forecast on the Demand Forecasting page first."
        )
        return result
    if len(batches) == 0:
        result["ok"] = True
        result["message"] = "This medicine has no stock in any batch."
        result["summary"] = {"recorded_units": 0, "expired_units": 0, "non_expired_units": 0,
                             "usable_units": 0, "at_risk_units": 0}
        return result

    detail, summary = calculate_expiry_aware_stock(batches, make_forecast_lookup(forecast_table), today)
    result["ok"] = True
    result["detail"] = detail
    result["summary"] = summary
    return result


def get_expiry_counts(warning_days, today=None):
    """Numbers for the dashboard: expired / near-expiry batches and units."""
    report = get_expiry_report(warning_days, today)
    expired = report[report["expiry_status"] == "Expired"]
    near = report[report["expiry_status"] == "Near expiry"]
    return {
        "expired_batches": len(expired),
        "expired_units": int(expired["quantity_available"].sum()),
        "near_expiry_batches": len(near),
        "near_expiry_units": int(near["quantity_available"].sum()),
    }


def list_medicines():
    return db.read_table("SELECT medicine_id, medicine_name FROM medicines ORDER BY medicine_id")
