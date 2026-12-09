"""
modules/reorder.py - reorder point, alerts and suggested order quantity (SRS FR-10, FR-11, BR-01..03, BR-07).

1) AVERAGE DAILY DEMAND (BR-01) - the period is always shown to the user.
   Default: the last 30 days of recorded sales history (days with no sales count as 0).
   Other choices: last 60 or 90 days, or the average of the saved 30-day AI forecast.
   Example: 300 units sold in the last 30 days -> 300 / 30 = 10 units per day.

2) REORDER POINT (BR-02) - WHEN to reorder:
      Reorder Point = (Average Daily Demand x Supplier Lead Time) + Safety Stock
      Example: (10 x 5) + 20 = 70 units.
   It means: "while we wait 5 days for the supplier we will sell about 50 units,
   plus we keep 20 spare units in case sales are higher than expected".

3) TWO SEPARATE ALERTS (approved decision 1), both use EXPIRY-AWARE usable stock:
      Reorder alert   : usable stock <= reorder point
      Low-stock alert : usable stock <= safety stock (more serious)
   Expired and at-risk units are NOT counted (BR-03).

4) SUGGESTED ORDER QUANTITY (FR-11, BR-07) - HOW MUCH to reorder:
      replenishment period = supplier lead time + order cycle (default 30 days)
      suggested quantity   = forecast demand over the replenishment period
                             + safety stock - usable stock      (never below 0, rounded up)
   Example: forecast 10/day, lead time 5, order cycle 30 -> period 35 days -> demand 350.
            350 + 20 - 250 usable = 120 units suggested.
   The reorder point says WHEN; the suggested quantity says HOW MUCH.
   The app NEVER places an order: every suggestion is for the pharmacy user to review.
"""

import math

import pandas as pd

from database import db
from ml.forecasting import get_latest_forecast, make_forecast_lookup, total_demand
from ml.preprocessing import get_daily_sales
from modules.common import get_today
from modules.expiry import get_expiry_aware_stock_for_medicine

DEMAND_METHODS = [
    "Last 30 days of history",
    "Last 60 days of history",
    "Last 90 days of history",
    "Average of the 30-day AI forecast",
]
DEFAULT_ORDER_CYCLE_DAYS = 30


def average_daily_demand_from_history(daily, number_of_days):
    """Average units per day over the last number_of_days days of history.

    daily is the zero-filled daily series from ml/preprocessing.py.
    Returns a dictionary with the average and the exact period used, or None if no history.
    """
    if len(daily) == 0:
        return None
    last_days = daily.tail(number_of_days)
    days_used = len(last_days)
    average = float(last_days["quantity"].sum()) / days_used
    note = ""
    if days_used < number_of_days:
        note = f"Only {days_used} days of history exist, so all of them were used."
    return {
        "average": average,
        "period": f"{last_days['date'].iloc[0]} to {last_days['date'].iloc[-1]} ({days_used} days)",
        "note": note,
    }


def average_daily_demand_from_forecast(forecast_table):
    if forecast_table is None or len(forecast_table) == 0:
        return None
    average = float(forecast_table["predicted_quantity"].mean())
    return {
        "average": average,
        "period": f"AI forecast {forecast_table['date'].iloc[0]} to {forecast_table['date'].iloc[-1]} "
                  f"({len(forecast_table)} days)",
        "note": "",
    }


def calculate_reorder_point(average_daily_demand, lead_time_days, safety_stock):
    """Reorder Point = (Average Daily Demand x Supplier Lead Time) + Safety Stock."""
    return average_daily_demand * lead_time_days + safety_stock


def calculate_suggested_quantity(demand_over_period, safety_stock, usable_stock):
    """max(0, demand over replenishment period + safety stock - usable stock), rounded up."""
    needed = demand_over_period + safety_stock - usable_stock
    if needed <= 0:
        return 0
    return int(math.ceil(needed - 1e-9))


def check_alerts(usable_stock, reorder_point, safety_stock):
    """Return (reorder_alert, low_stock_alert) as True/False."""
    reorder_alert = usable_stock <= reorder_point
    low_stock_alert = usable_stock <= safety_stock
    return reorder_alert, low_stock_alert


def alert_status_text(reorder_alert, low_stock_alert):
    if low_stock_alert:
        return "LOW STOCK + REORDER"
    if reorder_alert:
        return "REORDER"
    return "OK"


def build_reorder_row(medicine, demand_method, order_cycle_days, today):
    """All reorder numbers for one medicine (a dictionary). Missing data is reported, never invented."""
    lead_time = int(medicine["supplier_lead_time_days"])
    safety_stock = int(medicine["safety_stock_units"])
    row = {
        "medicine_id": medicine["medicine_id"],
        "medicine_name": medicine["medicine_name"],
        "average_daily_demand": None,
        "demand_period": "",
        "supplier_lead_time_days": lead_time,
        "safety_stock_units": safety_stock,
        "reorder_point": None,
        "recorded_units": None,
        "expired_units": None,
        "at_risk_units": None,
        "usable_units": None,
        "reorder_alert": "Not calculated",
        "low_stock_alert": "Not calculated",
        "status": "Not calculated",
        "replenishment_period_days": lead_time + order_cycle_days,
        "forecast_demand_in_period": None,
        "suggested_order_quantity": None,
        "notes": "",
    }
    notes = []

    run, forecast_table = get_latest_forecast(medicine["medicine_id"])
    if demand_method == "Average of the 30-day AI forecast":
        demand = average_daily_demand_from_forecast(forecast_table)
    else:
        number_of_days = int(demand_method.split()[1])
        daily, _ = get_daily_sales(medicine["medicine_id"])
        demand = average_daily_demand_from_history(daily, number_of_days)

    if demand is None:
        notes.append("No demand data (no sales history / no forecast), so the reorder point cannot be calculated.")
    else:
        row["average_daily_demand"] = round(demand["average"], 2)
        row["demand_period"] = demand["period"]
        row["reorder_point"] = round(calculate_reorder_point(demand["average"], lead_time, safety_stock), 1)
        if demand["note"]:
            notes.append(demand["note"])

    stock = get_expiry_aware_stock_for_medicine(medicine["medicine_id"], today)
    if not stock["ok"]:
        notes.append(stock["message"])
        recorded = 0
        for batch in stock["batches"]:
            recorded = recorded + batch["quantity_available"]
        row["recorded_units"] = recorded
    else:
        summary = stock["summary"]
        row["recorded_units"] = summary["recorded_units"]
        row["expired_units"] = summary["expired_units"]
        row["at_risk_units"] = summary["at_risk_units"]
        row["usable_units"] = summary["usable_units"]

    if row["reorder_point"] is not None and row["usable_units"] is not None:
        reorder_alert, low_stock_alert = check_alerts(row["usable_units"], row["reorder_point"], safety_stock)
        row["reorder_alert"] = "Yes" if reorder_alert else "No"
        row["low_stock_alert"] = "Yes" if low_stock_alert else "No"
        row["status"] = alert_status_text(reorder_alert, low_stock_alert)

    if forecast_table is not None and row["usable_units"] is not None:
        lookup = make_forecast_lookup(forecast_table)
        period_demand = total_demand(lookup, today, row["replenishment_period_days"])
        row["forecast_demand_in_period"] = round(period_demand, 1)
        row["suggested_order_quantity"] = calculate_suggested_quantity(
            period_demand, safety_stock, row["usable_units"]
        )
    else:
        notes.append("Suggested quantity needs a saved AI forecast and expiry-aware usable stock.")

    # Remove repeated notes but keep their order.
    unique_notes = []
    for note in notes:
        if note not in unique_notes:
            unique_notes.append(note)
    row["notes"] = " ".join(unique_notes)
    return row


def build_reorder_table(demand_method=DEMAND_METHODS[0], order_cycle_days=DEFAULT_ORDER_CYCLE_DAYS, today=None):
    """Reorder table for every medicine."""
    if today is None:
        today = get_today()
    medicines = db.read_table("SELECT * FROM medicines ORDER BY medicine_id")
    rows = []
    for _, medicine in medicines.iterrows():
        rows.append(build_reorder_row(medicine, demand_method, order_cycle_days, today))
    table = pd.DataFrame(rows)
    # Whole-number columns: "Int64" keeps them as whole numbers even when some are missing.
    for column in ["recorded_units", "expired_units", "at_risk_units", "usable_units", "suggested_order_quantity"]:
        if column in table.columns:
            table[column] = pd.to_numeric(table[column]).astype("Int64")
    return table
