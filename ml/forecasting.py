"""
ml/forecasting.py - the complete AI pipeline for one medicine, plus saving/reading results.

run_forecast_for_medicine() does everything in order:
  1. preprocessing  -> clean daily sales series (ml/preprocessing.py)
  2. evaluation     -> Linear Regression + Random Forest, WITH and WITHOUT calendar
                       features = 4 variants, each tested on the held-out test period
  3. choose         -> the variant with the LOWEST test MAE (no model is assumed better)
  4. final model    -> the chosen variant is retrained on all history
  5. forecast       -> next 30 days, day by day (the 7-day forecast = first 7 of them)
  6. save           -> results go into forecast_runs and forecast_values

DATES: forecast day 1 is the day AFTER the last recorded sales day.
When the history ends yesterday (normal case), day 1 is today.
"""

from datetime import timedelta

import pandas as pd

from database import db
from ml.features import group_feature_importance
from ml.models import MODEL_NAMES, evaluate_models, predict_day_by_day, train_on_all_history
from ml.preprocessing import get_daily_sales, get_holiday_set
from modules.common import date_to_text, get_today, parse_date

FORECAST_DAYS = 30
SHORT_FORECAST_DAYS = 7
STALE_HISTORY_DAYS = 7  # warn if the last sale is older than this


def run_forecast_for_medicine(medicine_id, today=None):
    """Train, test, forecast and save. Returns a result dictionary.

    Raises ValueError with a readable message when a forecast is not possible.
    """
    if today is None:
        today = get_today()

    daily, info = get_daily_sales(medicine_id)
    if len(daily) == 0:
        raise ValueError("This medicine has no sales history yet, so no forecast can be made.")

    dates = list(daily["date"])
    values = list(daily["quantity"])
    holiday_set = get_holiday_set()

    # Step 2: evaluate 4 variants (ValueError is raised here if data is too short).
    with_calendar = evaluate_models(dates, values, holiday_set, use_calendar=True)
    without_calendar = evaluate_models(dates, values, holiday_set, use_calendar=False)

    # Step 3: choose the variant with the lowest test MAE.
    candidates = []
    for model_name in MODEL_NAMES:
        candidates.append((with_calendar["metrics"][model_name][0], model_name, True))
        candidates.append((without_calendar["metrics"][model_name][0], model_name, False))
    candidates.sort(key=lambda item: item[0])
    best_mae, best_model_name, best_uses_calendar = candidates[0]
    chosen_label = best_model_name + (" (with calendar)" if best_uses_calendar else " (without calendar)")

    # Step 4 + 5: retrain the chosen variant on all history and forecast 30 days.
    last_history_date = dates[-1]
    forecast_dates = []
    for day_number in range(1, FORECAST_DAYS + 1):
        forecast_dates.append(last_history_date + timedelta(days=day_number))

    final_forecasts = {}
    for model_name in MODEL_NAMES:
        final_model = train_on_all_history(model_name, dates, values, holiday_set, best_uses_calendar)
        final_forecasts[model_name] = predict_day_by_day(
            final_model, values, forecast_dates, holiday_set, best_uses_calendar
        )

    forecast_table = pd.DataFrame(
        {
            "date": forecast_dates,
            "predicted_quantity": final_forecasts[best_model_name],
            "Linear Regression": final_forecasts["Linear Regression"],
            "Random Forest": final_forecasts["Random Forest"],
        }
    )

    # Feature importance comes from the Random Forest WITH calendar features,
    # trained on the training period.
    random_forest = with_calendar["models"]["Random Forest"]
    importance = group_feature_importance(with_calendar["feature_columns"], random_forest.feature_importances_)
    top_three = []
    for _, row in importance.head(3).iterrows():
        top_three.append(f"{row['feature']} ({row['importance']:.2f})")

    run_id = save_forecast_run(
        medicine_id=medicine_id,
        today=today,
        chosen_label=chosen_label,
        with_calendar=with_calendar,
        without_calendar=without_calendar,
        info=info,
        top_features=", ".join(top_three),
        forecast_table=forecast_table,
    )

    days_since_last_sale = (today - last_history_date).days
    return {
        "run_id": run_id,
        "chosen_model": chosen_label,
        "chosen_model_name": best_model_name,
        "uses_calendar": best_uses_calendar,
        "with_calendar": with_calendar,
        "without_calendar": without_calendar,
        "forecast_table": forecast_table,
        "importance": importance,
        "info": info,
        "history_is_stale": days_since_last_sale > STALE_HISTORY_DAYS,
        "days_since_last_sale": days_since_last_sale,
    }


def save_forecast_run(medicine_id, today, chosen_label, with_calendar, without_calendar, info, top_features,
                      forecast_table):
    """Save one run. Older runs of the same medicine are removed (only the latest is kept)."""
    connection = db.get_connection()
    try:
        old_runs = connection.execute(
            "SELECT run_id FROM forecast_runs WHERE medicine_id = ?", (medicine_id,)
        ).fetchall()
        for old_run in old_runs:
            connection.execute("DELETE FROM forecast_values WHERE run_id = ?", (old_run["run_id"],))
        connection.execute("DELETE FROM forecast_runs WHERE medicine_id = ?", (medicine_id,))

        cursor = connection.execute(
            "INSERT INTO forecast_runs (medicine_id, run_date, chosen_model, lr_mae, lr_rmse, rf_mae, rf_rmse, "
            "lr_mae_no_calendar, lr_rmse_no_calendar, rf_mae_no_calendar, rf_rmse_no_calendar, "
            "train_rows, test_rows, history_start, history_end, test_start, top_features) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                medicine_id,
                date_to_text(today),
                chosen_label,
                with_calendar["metrics"]["Linear Regression"][0],
                with_calendar["metrics"]["Linear Regression"][1],
                with_calendar["metrics"]["Random Forest"][0],
                with_calendar["metrics"]["Random Forest"][1],
                without_calendar["metrics"]["Linear Regression"][0],
                without_calendar["metrics"]["Linear Regression"][1],
                without_calendar["metrics"]["Random Forest"][0],
                without_calendar["metrics"]["Random Forest"][1],
                with_calendar["train_rows"],
                with_calendar["test_rows"],
                date_to_text(info["start_date"]),
                date_to_text(info["end_date"]),
                date_to_text(with_calendar["test_start"]),
                top_features,
            ),
        )
        run_id = cursor.lastrowid
        for _, row in forecast_table.iterrows():
            connection.execute(
                "INSERT INTO forecast_values (run_id, forecast_date, predicted_quantity) VALUES (?, ?, ?)",
                (run_id, date_to_text(row["date"]), float(row["predicted_quantity"])),
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return run_id


def run_forecast_for_all(today=None, progress_callback=None):
    """Run the pipeline for every medicine. Returns a list of result rows."""
    medicines = db.read_table("SELECT medicine_id, medicine_name FROM medicines ORDER BY medicine_id")
    results = []
    for number, (_, medicine) in enumerate(medicines.iterrows(), start=1):
        if progress_callback is not None:
            progress_callback(number, len(medicines), medicine["medicine_name"])
        try:
            result = run_forecast_for_medicine(medicine["medicine_id"], today)
            results.append(
                {
                    "medicine_id": medicine["medicine_id"],
                    "medicine_name": medicine["medicine_name"],
                    "status": "Forecast created",
                    "details": f"Chosen model: {result['chosen_model']}",
                }
            )
        except ValueError as error:
            results.append(
                {
                    "medicine_id": medicine["medicine_id"],
                    "medicine_name": medicine["medicine_name"],
                    "status": "Not forecast",
                    "details": str(error),
                }
            )
    return results


def get_latest_run(medicine_id):
    """Latest saved run of a medicine as a dictionary (or None)."""
    row = db.read_one("SELECT * FROM forecast_runs WHERE medicine_id = ? ORDER BY run_id DESC LIMIT 1",
                      (medicine_id,))
    if row is None:
        return None
    return dict(row)


def get_latest_forecast(medicine_id):
    """Return (run dictionary, forecast DataFrame) or (None, None) if no forecast exists."""
    run = get_latest_run(medicine_id)
    if run is None:
        return None, None
    values = db.read_table(
        "SELECT forecast_date, predicted_quantity FROM forecast_values WHERE run_id = ? ORDER BY forecast_date",
        (run["run_id"],),
    )
    values["date"] = [parse_date(text) for text in values["forecast_date"]]
    return run, values[["date", "predicted_quantity"]]


def get_all_latest_runs():
    """Latest run of every medicine, with 7-day and 30-day totals."""
    runs = db.read_table(
        "SELECT r.*, m.medicine_name FROM forecast_runs r "
        "JOIN medicines m ON m.medicine_id = r.medicine_id ORDER BY r.medicine_id"
    )
    totals_7 = []
    totals_30 = []
    for _, run in runs.iterrows():
        values = db.read_table(
            "SELECT predicted_quantity FROM forecast_values WHERE run_id = ? ORDER BY forecast_date",
            (int(run["run_id"]),),
        )
        totals_7.append(round(values["predicted_quantity"].head(SHORT_FORECAST_DAYS).sum(), 1))
        totals_30.append(round(values["predicted_quantity"].sum(), 1))
    runs["forecast_7_days"] = totals_7
    runs["forecast_30_days"] = totals_30
    return runs


def make_forecast_lookup(forecast_table):
    """Turn a forecast table into a dictionary {date: predicted quantity}."""
    lookup = {}
    for _, row in forecast_table.iterrows():
        lookup[row["date"]] = float(row["predicted_quantity"])
    return lookup


def demand_on_day(forecast_lookup, day):
    """Forecast demand for one day.

    - inside the 30-day forecast: the forecast value for that day
    - after the 30 days: the AVERAGE daily forecast (a flat rate) - documented assumption,
      because batches can expire long after the 30-day forecast ends.
    """
    if day in forecast_lookup:
        return forecast_lookup[day]
    return sum(forecast_lookup.values()) / len(forecast_lookup)


def total_demand(forecast_lookup, start_day, number_of_days):
    """Total forecast demand for number_of_days days starting at start_day."""
    total = 0.0
    for offset in range(number_of_days):
        total = total + demand_on_day(forecast_lookup, start_day + timedelta(days=offset))
    return total
