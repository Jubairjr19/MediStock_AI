"""
pages/0_Dashboard.py - MediStock AI home page: the DASHBOARD (SRS FR-12).

It opens first when you run:   streamlit run app.py
This page only READS and SUMMARISES data; all calculations live in the
modules/ and ml/ folders so they can be tested and explained separately.
Card colours have a meaning (see modules/theme.py): green = healthy, amber = warning,
red = critical/expired, teal = AI results, navy = general information.
"""

from modules.package_check import stop_if_packages_missing

stop_if_packages_missing()

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from database import db  # noqa: E402
from ml.forecasting import get_all_latest_runs, run_forecast_for_all  # noqa: E402
from modules import charts  # noqa: E402
from modules.common import get_today  # noqa: E402
from modules.expiry import WARNING_PERIODS, get_expiry_counts, get_expiry_report  # noqa: E402
from modules.reorder import build_reorder_table  # noqa: E402
from modules.sample_data import load_sample_data  # noqa: E402
from modules.theme import section, stat_cards, style_table, tone_if  # noqa: E402
from modules.ui import ESTIMATE_NOTE, setup_page, show_chart, show_remembered_message  # noqa: E402

setup_page("MediStock AI Dashboard", icon="💊",
           subtitle="AI-based medicine demand forecasting and expiry-aware inventory management · CSE 422")
show_remembered_message()

today = get_today()
medicine_count = db.count_rows("medicines")

# ---------------------------------------------------------------- first start
if medicine_count == 0:
    with st.container(border=True):
        st.markdown("#### 👋 Welcome to MediStock AI")
        st.info(
            "The database is empty. Add medicines on the **Medicine Management** page, or load the "
            "FICTIONAL demonstration data to explore every feature."
        )
        if st.button("Load fictional sample data", type="primary", icon=":material/science:"):
            with st.spinner("Creating sample data..."):
                summary = load_sample_data()
            st.session_state["last_message"] = (
                True,
                f"Loaded {summary['medicines']} fictional medicines, {summary['sales_rows']} daily sales rows "
                f"({summary['history_start']} to {summary['history_end']}) and {summary['batches']} batches. "
                "Next: train the AI forecasts below.",
            )
            st.rerun()
    st.stop()

runs = get_all_latest_runs()

# ---------------------------------------------------------------- controls
control_column_1, control_column_2 = st.columns([3, 2], vertical_alignment="bottom")
with control_column_1:
    warning_days = st.radio("Near-expiry warning period", WARNING_PERIODS, index=2, horizontal=True,
                            format_func=lambda days: f"{days} days")
with control_column_2:
    train_clicked = st.button("Train / refresh AI forecasts for all medicines",
                              type="primary" if len(runs) == 0 else "secondary",
                              icon=":material/model_training:", width="stretch")
if len(runs) == 0:
    st.info(
        "No AI forecasts yet. Expiry-aware usable stock, reorder alerts and suggestions need a forecast. "
        "Train them for every medicine now (about 3 seconds per medicine)."
    )
if train_clicked:
    progress = st.progress(0.0, text="Starting...")

    def show_progress(number, total, name):
        progress.progress(number / total, text=f"Training {number}/{total}: {name}")

    results = run_forecast_for_all(progress_callback=show_progress)
    created = len([row for row in results if row["status"] == "Forecast created"])
    st.session_state["last_message"] = (True, f"Forecasts created for {created} of {len(results)} medicines.")
    st.session_state["train_all_results"] = results
    st.rerun()

if "train_all_results" in st.session_state:
    with st.expander("Result of the last 'train all' run"):
        st.dataframe(style_table(pd.DataFrame(st.session_state["train_all_results"]), status_columns=["status"]),
                     hide_index=True)

# ---------------------------------------------------------------- calculations (unchanged)
reorder_table = build_reorder_table(today=today)
expiry_counts = get_expiry_counts(warning_days, today)
calculated = reorder_table.dropna(subset=["usable_units"])
low_stock_count = int((reorder_table["low_stock_alert"] == "Yes").sum())
reorder_count = int((reorder_table["reorder_alert"] == "Yes").sum())
at_risk_total = int(calculated["at_risk_units"].sum()) if len(calculated) else None
reorder_rows = reorder_table[reorder_table["reorder_alert"] == "Yes"]
suggested_total = int(reorder_rows["suggested_order_quantity"].fillna(0).sum()) if len(reorder_rows) else 0

# ---------------------------------------------------------------- summary cards
section("Inventory overview")
stat_cards([
    {"label": "Total medicines", "value": medicine_count, "icon": "💊", "tone": "neutral",
     "note": "registered in the database"},
    {"label": "Total inventory", "value": f"{int(reorder_table['recorded_units'].sum()):,}", "icon": "📦",
     "tone": "neutral", "note": "recorded units in all batches"},
    {"label": "Expiry-aware usable stock",
     "value": f"{int(calculated['usable_units'].sum()):,}" if len(calculated) else "—", "icon": "✅",
     "tone": "good", "note": "units expected to sell in time"},
    {"label": "Stock at risk of expiring", "value": f"{at_risk_total:,}" if at_risk_total is not None else "—",
     "icon": "⚠️", "tone": tone_if(at_risk_total, "warning"), "note": "may expire before it sells"},
])

section("Alerts", f"near-expiry window: {warning_days} days")
stat_cards([
    {"label": "Low-stock alerts", "value": low_stock_count, "icon": "📉", "tone": tone_if(low_stock_count, "warning"),
     "note": "usable stock ≤ safety stock"},
    {"label": "Reorder recommendations", "value": reorder_count, "icon": "🛒",
     "tone": tone_if(reorder_count, "warning"),
     "note": f"{suggested_total:,} units suggested for review" if reorder_count else "usable stock ≤ reorder point"},
    {"label": "Expired batches", "value": expiry_counts["expired_batches"], "icon": "⛔",
     "tone": tone_if(expiry_counts["expired_batches"], "critical"),
     "note": f"{expiry_counts['expired_units']:,} units can never be sold"},
    {"label": f"Near-expiry batches (≤ {warning_days} days)", "value": expiry_counts["near_expiry_batches"],
     "icon": "⏳", "tone": tone_if(expiry_counts["near_expiry_batches"], "warning"),
     "note": f"{expiry_counts['near_expiry_units']:,} units"},
])

section("AI demand forecasting", "saved forecasts, estimates only", tone="ai")
total_7 = runs["forecast_7_days"].sum() if len(runs) else 0
total_30 = runs["forecast_30_days"].sum() if len(runs) else 0
lr_wins = int(runs["chosen_model"].str.startswith("Linear").sum()) if len(runs) else 0
stat_cards([
    {"label": "Medicines with a forecast", "value": f"{len(runs)} / {medicine_count}", "icon": "🤖", "tone": "ai",
     "note": "trained with LR and Random Forest"},
    {"label": "Forecast demand · next 7 days", "value": f"{total_7:,.0f}", "icon": "📈", "tone": "ai",
     "note": "units, all medicines"},
    {"label": "Forecast demand · next 30 days", "value": f"{total_30:,.0f}", "icon": "🗓️", "tone": "ai",
     "note": "units, all medicines"},
    {"label": "Best model (lowest test MAE)", "value": f"LR {lr_wins} · RF {len(runs) - lr_wins}", "icon": "🏆",
     "tone": "ai", "note": "number of medicines each model won"},
])
st.caption(ESTIMATE_NOTE)

not_calculated = reorder_table[reorder_table["status"] == "Not calculated"]
if len(not_calculated) > 0:
    st.warning(
        "Alerts could not be calculated for: " + ", ".join(not_calculated["medicine_id"])
        + ". See the notes on the Reorder Suggestions page (usually: no forecast or too little history)."
    )

# ---------------------------------------------------------------- alerts
# Stock and expiry alerts are shown at full width so no column is cut off.
with st.container(border=True):
    st.markdown("##### 🛒 Stock alerts")
    st.caption("Based on expiry-aware usable stock. Amber = action needed.")
    alerts = reorder_table[reorder_table["status"].isin(["REORDER", "LOW STOCK + REORDER"])]
    if len(alerts) == 0:
        st.success("No low-stock or reorder alerts.")
    else:
        st.dataframe(
            style_table(alerts[["medicine_id", "medicine_name", "status", "usable_units", "reorder_point",
                                "safety_stock_units", "suggested_order_quantity"]], status_columns=["status"]),
            hide_index=True,
            column_config={
                "medicine_id": st.column_config.TextColumn("Medicine ID"),
                "medicine_name": st.column_config.TextColumn("Medicine", width="large"),
                "status": st.column_config.TextColumn("Status", width="medium"),
                "usable_units": st.column_config.NumberColumn("Usable units"),
                "reorder_point": st.column_config.NumberColumn("Reorder point", format="%.1f"),
                "safety_stock_units": st.column_config.NumberColumn("Safety stock"),
                "suggested_order_quantity": st.column_config.NumberColumn("Suggested qty (review)"),
            },
        )
    st.page_link("pages/6_Reorder_Suggestions.py", label="Open Reorder Suggestions", icon=":material/arrow_forward:")
with st.container(border=True):
    st.markdown("##### ⏳ Expiry alerts")
    st.caption(f"Expired (red) or expiring within {warning_days} days (amber).")
    report = get_expiry_report(warning_days, today)
    expiry_alerts = report[report["expiry_status"] != "OK"]
    if len(expiry_alerts) == 0:
        st.success("No expired or near-expiry batches.")
    else:
        st.dataframe(
            style_table(expiry_alerts[["medicine_id", "batch_number", "quantity_available", "expiry_date",
                                       "days_until_expiry", "expiry_status"]],
                        status_columns=["expiry_status"], days_columns=["days_until_expiry"]),
            hide_index=True,
            column_config={
                "medicine_id": st.column_config.TextColumn("Medicine ID"),
                "batch_number": st.column_config.TextColumn("Batch"),
                "quantity_available": st.column_config.NumberColumn("Units"),
                "expiry_date": st.column_config.TextColumn("Expiry date"),
                "days_until_expiry": st.column_config.NumberColumn("Days left"),
                "expiry_status": st.column_config.TextColumn("Status", width="medium"),
            },
        )
    st.page_link("pages/5_Expiry_Alerts.py", label="Open Expiry Alerts", icon=":material/arrow_forward:")

# ---------------------------------------------------------------- charts
section("Sales and stock")
sales = db.read_table("SELECT sale_date, SUM(quantity_sold) AS quantity FROM sales GROUP BY sale_date ORDER BY sale_date")
chart_column_1, chart_column_2 = st.columns(2)
with chart_column_1:
    with st.container(border=True):
        if len(sales) == 0:
            st.info("No sales recorded yet.")
        else:
            sales["date"] = pd.to_datetime(sales["sale_date"])
            show_chart(charts.total_sales_chart(sales.tail(90), "Units sold per day, all medicines (last 90 days)",
                                                 width=6.2))
with chart_column_2:
    with st.container(border=True):
        if len(calculated) == 0:
            st.info("Stock status appears after forecasts are trained.")
        else:
            show_chart(charts.stock_status_chart(reorder_table, width=6.2))

# ---------------------------------------------------------------- forecasts
section("AI forecast summary", "per medicine", tone="ai")
if len(runs) == 0:
    st.info("No forecasts saved yet.")
else:
    summary = pd.DataFrame(
        {
            "Medicine": runs["medicine_id"] + " - " + runs["medicine_name"],
            "Chosen model": runs["chosen_model"],
            "Next 7 days (units)": runs["forecast_7_days"],
            "Next 30 days (units)": runs["forecast_30_days"],
            "LR test MAE": runs["lr_mae"].round(2),
            "RF test MAE": runs["rf_mae"].round(2),
            "LR test RMSE": runs["lr_rmse"].round(2),
            "RF test RMSE": runs["rf_rmse"].round(2),
            "Top Random Forest features": runs["top_features"],
            "Trained on": runs["run_date"],
        }
    )
    st.dataframe(style_table(summary, ai_columns=["Next 7 days (units)", "Next 30 days (units)"]), hide_index=True)
    st.caption("MAE/RMSE come from the held-out test period (with calendar features). "
               "Full comparison, charts and feature importance: AI Demand Forecasting page.")
    st.page_link("pages/4_Demand_Forecasting.py", label="Open AI Demand Forecasting", icon=":material/insights:")

# ---------------------------------------------------------------- navigation
section("Go to")
link_columns = st.columns(4)
links = [
    ("pages/1_Medicine_Management.py", "Medicines", ":material/medication:", "Add, edit and search medicines"),
    ("pages/2_Sales_Management.py", "Sales", ":material/receipt_long:", "Record sales, import CSV"),
    ("pages/3_Batch_Inventory.py", "Batches / Inventory", ":material/inventory_2:", "Stock by batch and expiry"),
    ("pages/7_Data_and_Export.py", "Data and Export", ":material/database:", "Sample data and CSV reports"),
]
for column, (page, label, icon, description) in zip(link_columns, links):
    with column.container(border=True):
        st.page_link(page, label=label, icon=icon)
        st.caption(description)
