"""
pages/7_Data_and_Export.py - sample data, data quality overview and CSV exports (SRS FR-03, FR-13, FR-14).
"""

from modules.package_check import stop_if_packages_missing

stop_if_packages_missing()

import streamlit as st  # noqa: E402

from database import db  # noqa: E402
from ml.forecasting import get_all_latest_runs  # noqa: E402
from ml.preprocessing import data_quality_summary  # noqa: E402
from modules import sales  # noqa: E402
from modules.common import get_today  # noqa: E402
from modules.expiry import get_expiry_report  # noqa: E402
from modules.inventory import get_batches  # noqa: E402
from modules.reorder import build_reorder_table  # noqa: E402
from modules.sample_data import load_sample_data  # noqa: E402
from modules.theme import stat_cards, style_table  # noqa: E402
from modules.ui import download_csv, remember_message, setup_page, show_remembered_message  # noqa: E402

setup_page("Data and Export", icon="💾", subtitle="Fictional sample data, data quality and CSV reports")
show_remembered_message()
today = get_today()

sample_tab, quality_tab, export_tab = st.tabs(["Sample data", "Data quality", "CSV export"])

with sample_tab:
    st.markdown(
        "The sample data is **FICTIONAL** and made only for demonstration (9 medicines, two years of daily sales "
        "ending yesterday, 15 batches with expiry dates relative to today, and sample holiday dates). It is "
        "created by `data/generate_sample_data.py` with a fixed random seed, so it is reproducible."
    )
    confirm_load = st.checkbox("I understand that loading sample data DELETES all current data in the database")
    if st.button("Load fictional sample data", type="primary", disabled=not confirm_load, icon=":material/science:"):
        with st.spinner("Creating sample data..."):
            summary = load_sample_data(today)
        remember_message(
            True,
            f"Loaded {summary['medicines']} medicines, {summary['sales_rows']} sales rows "
            f"({summary['history_start']} to {summary['history_end']}), {summary['batches']} batches and "
            f"{summary['holidays']} holidays. Next: train forecasts on the Dashboard or Demand Forecasting page.",
        )
        for key in list(st.session_state.keys()):
            if key.startswith("forecast_result_") or key == "train_all_results":
                del st.session_state[key]
        st.rerun()

    st.divider()
    confirm_reset = st.checkbox("I understand that this deletes ALL medicines, sales, batches, holidays and forecasts")
    if st.button("Empty the database", disabled=not confirm_reset, icon=":material/delete_forever:"):
        db.clear_all_data()
        for key in list(st.session_state.keys()):
            if key.startswith("forecast_result_") or key == "train_all_results":
                del st.session_state[key]
        remember_message(True, "The database is now empty.")
        st.rerun()

with quality_tab:
    st.write("How each medicine's sales history looks after preprocessing (see ml/preprocessing.py for the rules).")
    quality = data_quality_summary()
    quality_view = style_table(quality)
    if "warning" in quality.columns:
        # amber cell when a medicine has a long gap in its history
        quality_view = quality_view.map(
            lambda value: "background-color: #FEF3C7; color: #B45309; font-weight: 700;" if value else "",
            subset=["warning"])
    st.dataframe(quality_view, hide_index=True)
    st.caption("Rules: several rows on one day are added together; a day without a record between the first and "
               "last date counts as 0 units; invalid rows are rejected at import and never reach this step.")
    counts = {table: db.count_rows(table) for table in
              ["medicines", "sales", "batches", "sale_allocations", "holidays", "forecast_runs", "forecast_values"]}
    icons = {"medicines": "💊", "sales": "🧾", "batches": "📦", "sale_allocations": "🔁", "holidays": "🎉",
             "forecast_runs": "🤖", "forecast_values": "📈"}
    st.markdown("**Rows per database table**")
    stat_cards([{"label": table, "value": f"{count:,}", "icon": icons[table],
                 "tone": "ai" if table.startswith("forecast") else "neutral", "note": ""}
                for table, count in counts.items()])

with export_tab:
    st.write("Each button downloads a CSV file with clear column names.")
    export_columns = st.columns(3)
    all_sales = sales.get_sales()
    with export_columns[0].container(border=True):
        st.markdown("##### 🧾 Sales")
        st.caption("Every recorded sale with its source.")
        download_csv(all_sales, f"medistock_sales_history_{today}.csv", f"Sales history ({len(all_sales)} rows)")

    batches = get_batches(today=today)
    with export_columns[1].container(border=True):
        st.markdown("##### 📦 Inventory")
        st.caption("All batches with days until expiry.")
        download_csv(batches, f"medistock_inventory_batches_{today}.csv", f"Inventory batches ({len(batches)} rows)")

    expiry_alerts = get_expiry_report(30, today)
    expiry_alerts = expiry_alerts[expiry_alerts["expiry_status"] != "OK"]
    with export_columns[2].container(border=True):
        st.markdown("##### ⏳ Expiry")
        st.caption("Expired and near-expiry batches.")
        download_csv(expiry_alerts, f"medistock_expiry_alerts_30days_{today}.csv",
                     f"Expiry alerts, 30-day window ({len(expiry_alerts)} rows)")
    export_columns = st.columns(3)

    forecasts = db.read_table(
        "SELECT r.medicine_id, m.medicine_name, v.forecast_date, ROUND(v.predicted_quantity, 2) AS predicted_units, "
        "r.chosen_model, r.run_date FROM forecast_values v JOIN forecast_runs r ON r.run_id = v.run_id "
        "JOIN medicines m ON m.medicine_id = r.medicine_id ORDER BY r.medicine_id, v.forecast_date"
    )
    with export_columns[0].container(border=True):
        st.markdown("##### 📈 AI forecasts")
        st.caption("Daily 30-day forecast per medicine.")
        download_csv(forecasts, f"medistock_forecast_results_{today}.csv", f"Forecast results ({len(forecasts)} rows)")

    performance = get_all_latest_runs()
    with export_columns[1].container(border=True):
        st.markdown("##### 🤖 Model performance")
        st.caption("MAE and RMSE of every model variant.")
        download_csv(performance, f"medistock_model_performance_{today}.csv",
                     f"Model performance, MAE/RMSE ({len(performance)} rows)")

    reorder = build_reorder_table(today=today)
    with export_columns[2].container(border=True):
        st.markdown("##### 🛒 Reorder")
        st.caption("Reorder points, alerts and suggestions.")
        download_csv(reorder, f"medistock_reorder_summary_{today}.csv", f"Reorder summary ({len(reorder)} rows)")
    st.caption("The reorder export uses the default settings (last 30 days of history, 30-day order cycle). "
               "Other settings can be exported from the Reorder Suggestions page.")
