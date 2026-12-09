"""
pages/4_Demand_Forecasting.py - AI demand forecasting, model evaluation, feature importance,
sales exploration and the editable holiday calendar (SRS FR-03..FR-06).

The AI work itself is in ml/forecasting.py; this page starts it and shows the results.
"""

from modules.package_check import stop_if_packages_missing

stop_if_packages_missing()

from datetime import timedelta  # noqa: E402

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from database import db  # noqa: E402
from ml.features import describe_calendar  # noqa: E402
from ml.forecasting import (SHORT_FORECAST_DAYS, get_latest_forecast, run_forecast_for_all,  # noqa: E402
                            run_forecast_for_medicine)
from ml.models import MIN_TRAINING_ROWS  # noqa: E402
from ml.preprocessing import LONG_GAP_DAYS, get_daily_sales, get_holiday_set  # noqa: E402
from modules import charts  # noqa: E402
from modules.common import date_to_text, get_today, parse_date  # noqa: E402
from modules.theme import badge_html, section, stat_cards, style_table  # noqa: E402
from modules.ui import (ESTIMATE_NOTE, download_csv, medicine_options, remember_message, setup_page,  # noqa: E402
                        show_chart, show_remembered_message)

setup_page("AI Demand Forecasting", icon="🤖",
           subtitle="Linear Regression vs Random Forest · chronological testing · 7- and 30-day forecasts")
show_remembered_message()
st.caption(ESTIMATE_NOTE)

options = medicine_options()
if len(options) == 0:
    st.info("Add medicines and sales first.")
    st.stop()

today = get_today()
select_column, button_column_1, button_column_2 = st.columns([2.4, 2.4, 1.4], vertical_alignment="bottom")
chosen_label = select_column.selectbox("Medicine", list(options.keys()), key="forecast_medicine")
medicine_id = options[chosen_label]
result_key = f"forecast_result_{medicine_id}"

if button_column_1.button("Train models and forecast this medicine", type="primary", icon=":material/model_training:",
                          width="stretch"):
    with st.spinner("Training Linear Regression and Random Forest, testing them and forecasting..."):
        try:
            st.session_state[result_key] = run_forecast_for_medicine(medicine_id, today)
            remember_message(True, f"Forecast created. Chosen model: {st.session_state[result_key]['chosen_model']}.")
        except ValueError as error:
            remember_message(False, f"Forecast not possible: {error}")
        except Exception as error:  # unexpected training problem -> readable message, no crash
            remember_message(False, f"Model training failed: {error}")
    st.rerun()
if button_column_2.button("Train all medicines", icon=":material/all_inclusive:", width="stretch"):
    progress = st.progress(0.0, text="Starting...")

    def show_progress(number, total, name):
        progress.progress(number / total, text=f"Training {number}/{total}: {name}")

    results = run_forecast_for_all(today, show_progress)
    created = len([row for row in results if row["status"] == "Forecast created"])
    remember_message(True, f"Forecasts created for {created} of {len(results)} medicines.")
    st.session_state["train_all_results"] = results
    st.rerun()

daily, info = get_daily_sales(medicine_id)
run, saved_forecast = get_latest_forecast(medicine_id)
result = st.session_state.get(result_key)
holiday_set = get_holiday_set()

if info["longest_gap_days"] > LONG_GAP_DAYS:
    st.warning(
        f"This medicine's history has a gap of {info['longest_gap_days']} days in a row with no sales record. "
        "Those days are counted as 0 units sold, which can pull the forecast down. If the gap is missing data "
        "(not real zero sales), correct or delete the isolated records on the Sales Management page."
    )

forecast_tab, evaluation_tab, explore_tab, holiday_tab = st.tabs(
    ["Forecast", "Model evaluation", "Explore sales data", "Holiday calendar"]
)

# ---------------------------------------------------------------- forecast
with forecast_tab:
    if run is None:
        st.info(
            f"No forecast saved for this medicine yet. Click **Train models and forecast this medicine**. "
            f"At least {MIN_TRAINING_ROWS + 7} days of sales history are needed."
        )
    else:
        forecast_table = result["forecast_table"] if result is not None else saved_forecast
        if (today - parse_date(run["history_end"])).days > 7:
            st.warning(
                f"The sales history ends on {run['history_end']}, more than 7 days ago. The forecast starts after "
                "that date, so recent days are estimates too. Add recent sales and retrain."
            )
        total_7 = forecast_table["predicted_quantity"].head(SHORT_FORECAST_DAYS).sum()
        total_30 = forecast_table["predicted_quantity"].sum()
        stat_cards([
            {"label": "Estimated demand · next 7 days", "value": f"{total_7:.0f} units", "icon": "📈", "tone": "ai",
             "note": f"from {forecast_table['date'].iloc[0]}"},
            {"label": "Estimated demand · next 30 days", "value": f"{total_30:.0f} units", "icon": "🗓️",
             "tone": "ai", "note": f"to {forecast_table['date'].iloc[-1]}"},
            {"label": "Average per day (30 days)", "value": f"{total_30 / len(forecast_table):.1f}", "icon": "➗",
             "tone": "ai", "note": "units per day"},
            {"label": "Chosen model", "value": run["chosen_model"].split(" (")[0], "icon": "🏆", "tone": "ai",
             "note": "lowest test MAE · " + run["chosen_model"].split(" (")[1].rstrip(")")},
        ])
        st.caption(
            f"Trained on {run['run_date']} using history {run['history_start']} to {run['history_end']}. "
            f"Forecast day 1 = {forecast_table['date'].iloc[0]} (the day after the last recorded sale)."
        )
        with st.container(border=True):
            show_chart(charts.forecast_chart(daily, forecast_table))

        rows = []
        for _, row in forecast_table.iterrows():
            calendar = describe_calendar(row["date"], holiday_set)
            rows.append({
                "date": date_to_text(row["date"]),
                "weekday": calendar["weekday"],
                "weekend": calendar["is_weekend"],
                "holiday": calendar["is_holiday"],
                "season": calendar["season"],
                "predicted_units (estimate)": round(row["predicted_quantity"], 1),
            })
        daily_forecast = pd.DataFrame(rows)
        forecast_column = "predicted_units (estimate)"
        seven_column, thirty_column = st.columns(2)
        with seven_column:
            section("Next 7 days", "daily estimate", tone="ai")
            st.dataframe(style_table(daily_forecast.head(SHORT_FORECAST_DAYS), ai_columns=[forecast_column]),
                         hide_index=True)
        with thirty_column:
            section("Next 30 days", "daily estimate", tone="ai")
            st.dataframe(style_table(daily_forecast, ai_columns=[forecast_column]), hide_index=True, height=300)
        download_csv(daily_forecast, f"medistock_forecast_{medicine_id}_{today}.csv", "Download forecast as CSV")

# ---------------------------------------------------------------- evaluation
with evaluation_tab:
    if run is None:
        st.info("Train the models first.")
    else:
        comparison = pd.DataFrame(
            {
                "Model": ["Linear Regression (with calendar)", "Random Forest (with calendar)",
                          "Linear Regression (without calendar)", "Random Forest (without calendar)"],
                "MAE": [run["lr_mae"], run["rf_mae"], run["lr_mae_no_calendar"], run["rf_mae_no_calendar"]],
                "RMSE": [run["lr_rmse"], run["rf_rmse"], run["lr_rmse_no_calendar"], run["rf_rmse_no_calendar"]],
            }
        )
        comparison["MAE"] = comparison["MAE"].round(3)
        comparison["RMSE"] = comparison["RMSE"].round(3)
        st.markdown(
            badge_html(f"{run['train_rows']} training days", "neutral") + " &nbsp;→&nbsp; "
            + badge_html(f"{run['test_rows']} test days from {run['test_start']}", "ai"),
            unsafe_allow_html=True,
        )
        st.caption("Chronological split: the models never saw the test days during training. The test is run in "
                   "30-day blocks, forecasting day by day like a real forecast.")

        section("MAE and RMSE on the test period", "lower is better", tone="ai")
        best_mae = comparison["MAE"].min()
        cards = []
        icons = {"Linear Regression": "📏", "Random Forest": "🌲"}
        for _, row in comparison.iterrows():
            model_name = row["Model"].split(" (")[0]
            is_chosen = row["Model"] == run["chosen_model"]
            cards.append({
                "label": row["Model"],
                "value": f"MAE {row['MAE']:.2f}",
                "icon": icons[model_name],
                "tone": "ai" if is_chosen else "neutral",
                "note": f"RMSE {row['RMSE']:.2f}" + ("  ·  ★ chosen (lowest MAE)" if is_chosen else
                                                       f"  ·  +{row['MAE'] - best_mae:.2f} vs best"),
            })
        stat_cards(cards)
        table_column, chart_column = st.columns([1.4, 2])
        with table_column:
            st.dataframe(comparison, hide_index=True)
        with chart_column:
            with st.container(border=True):
                show_chart(charts.model_comparison_chart(comparison))

        best_with = min(run["lr_mae"], run["rf_mae"])
        best_without = min(run["lr_mae_no_calendar"], run["rf_mae_no_calendar"])
        if best_with < best_without:
            st.success(f"In this test, calendar features LOWERED the best MAE from {best_without:.3f} to "
                       f"{best_with:.3f} units/day for this medicine.")
        else:
            st.info(f"In this test, calendar features did NOT lower the best MAE ({best_with:.3f} with vs "
                    f"{best_without:.3f} without). No improvement is claimed.")
        if run["lr_mae"] < run["rf_mae"]:
            st.write("With calendar features, **Linear Regression** had the lower MAE here. "
                     "Random Forest is not automatically better.")
        else:
            st.write("With calendar features, **Random Forest** had the lower MAE here.")

        with st.expander("What do MAE and RMSE mean?"):
            st.write(
                "**MAE** (Mean Absolute Error) = the average size of the mistakes, in units per day. "
                "Example: actual 10, 12, 8 and predicted 11, 10, 8 -> errors 1, 2, 0 -> MAE = 1.0.\n\n"
                "**RMSE** (Root Mean Squared Error) squares each error before averaging, then takes the square "
                "root: sqrt((1 + 4 + 0) / 3) = 1.29. Big mistakes count more. Lower is better for both."
            )

        if result is None:
            st.info("The test-period chart and the feature-importance chart are shown right after training. "
                    "Click **Train models and forecast this medicine** to see them.")
            st.write(f"Top Random Forest features from the saved run: {run['top_features']}")
        else:
            with_calendar = result["with_calendar"]
            section("Actual vs predicted", "held-out test period, with calendar features", tone="ai")
            with st.container(border=True):
                show_chart(charts.actual_vs_predicted_chart(with_calendar["test_table"]))
            section("Random Forest feature importance", "what the model relied on", tone="ai")
            importance_chart_column, importance_table_column = st.columns([3, 1.3])
            with importance_chart_column:
                with st.container(border=True):
                    show_chart(charts.feature_importance_chart(result["importance"]))
            with importance_table_column:
                st.dataframe(result["importance"].round(3), hide_index=True)
            st.caption(
                "Feature importance shows how much the Random Forest RELIED on each input when making splits "
                "(the values add up to 1). It does not prove that a feature CAUSES demand to change. "
                "month, weekday and season are each the total of their one-hot columns."
            )

# ---------------------------------------------------------------- explore
with explore_tab:
    if len(daily) == 0:
        st.info("This medicine has no sales history.")
    else:
        section("Preprocessing summary", f"{info['start_date']} to {info['end_date']}")
        stat_cards([
            {"label": "Sales rows", "value": f"{info['raw_rows']:,}", "icon": "🧾", "tone": "neutral",
             "note": "records in the database"},
            {"label": "Daily values", "value": f"{info['total_days']:,}", "icon": "📅", "tone": "neutral",
             "note": "one value per day for the AI"},
            {"label": "Days added together", "value": info["days_with_several_rows"], "icon": "➕", "tone": "neutral",
             "note": "several rows on one day"},
            {"label": "Days counted as 0", "value": info["zero_filled_days"], "icon": "0️⃣",
             "tone": "warning" if info["longest_gap_days"] > LONG_GAP_DAYS else "neutral",
             "note": f"longest gap: {info['longest_gap_days']} days"},
        ])
        if info["total_days"] < MIN_TRAINING_ROWS + 7:
            st.warning(f"Only {info['total_days']} days of history - too little for a reliable forecast "
                       f"(at least {MIN_TRAINING_ROWS + 7} days are needed).")
        with st.container(border=True):
            show_chart(charts.daily_sales_chart(daily, "Daily units sold (history)"))
        column_1, column_2 = st.columns(2)
        with column_1:
            with st.container(border=True):
                show_chart(charts.weekday_average_chart(daily))
        with column_2:
            with st.container(border=True):
                show_chart(charts.monthly_average_chart(daily))
        section("Calendar features of the next 7 days", "made by the same code used in training", tone="ai")
        preview = []
        for offset in range(1, 8):
            day = info["end_date"] + timedelta(days=offset)
            preview.append({"date": date_to_text(day), **describe_calendar(day, holiday_set)})
        st.dataframe(pd.DataFrame(preview), hide_index=True)
        st.caption("Weekend = Friday and Saturday (Bangladesh). Seasons: Winter Dec-Feb, Summer Mar-May, "
                   "Monsoon Jun-Sep, Autumn Oct-Nov (simplified, documented assumption).")

# ---------------------------------------------------------------- holidays
with holiday_tab:
    st.info("The included dates are SAMPLE, configurable demonstration dates (lunar holidays are approximate). "
            "They are not a complete official Bangladesh holiday calendar. Edit them here. "
            "Retrain the forecasts after changing holidays.")
    holidays = db.read_table("SELECT holiday_date, holiday_name FROM holidays ORDER BY holiday_date")
    st.dataframe(holidays, hide_index=True, height=250)
    with st.form("add_holiday_form", clear_on_submit=True):
        column_1, column_2 = st.columns([1, 2])
        holiday_date = column_1.date_input("Holiday date", value=None)
        holiday_name = column_2.text_input("Holiday name")
        if st.form_submit_button("Add holiday", icon=":material/event_available:"):
            if holiday_date is None or holiday_name.strip() == "":
                remember_message(False, "Please enter both a date and a name.")
            elif date_to_text(holiday_date) in set(holidays["holiday_date"]):
                remember_message(False, f"{holiday_date} is already in the calendar.")
            else:
                db.run_sql("INSERT INTO holidays (holiday_date, holiday_name) VALUES (?, ?)",
                           (date_to_text(holiday_date), holiday_name.strip()))
                remember_message(True, f"Holiday {holiday_date} added.")
            st.rerun()
    if len(holidays) > 0:
        to_remove = st.selectbox("Remove a holiday", list(holidays["holiday_date"] + " - " + holidays["holiday_name"]))
        if st.button("Remove selected holiday", icon=":material/delete:"):
            db.run_sql("DELETE FROM holidays WHERE holiday_date = ?", (to_remove.split(" - ")[0],))
            remember_message(True, f"Holiday {to_remove} removed.")
            st.rerun()
