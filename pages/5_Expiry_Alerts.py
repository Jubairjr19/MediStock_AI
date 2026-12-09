"""
pages/5_Expiry_Alerts.py - expired / near-expiry batches and expiry-aware usable stock
(SRS FR-08, FR-09, BR-04).
"""

from modules.package_check import stop_if_packages_missing

stop_if_packages_missing()

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from modules.common import get_today  # noqa: E402
from modules.expiry import WARNING_PERIODS, get_expiry_aware_stock_for_medicine, get_expiry_report  # noqa: E402
from modules.theme import section, stat_cards, stock_bar_html, style_table, tone_if  # noqa: E402
from modules.ui import ESTIMATE_NOTE, download_csv, medicine_options, setup_page  # noqa: E402

setup_page("Expiry Alerts", icon="⏳", subtitle="Expired and near-expiry batches, and stock that can really be sold before it expires")
options = medicine_options()
if len(options) == 0:
    st.info("Add medicines and batches first.")
    st.stop()

today = get_today()
warning_days = st.radio("Warning period", WARNING_PERIODS, index=2, horizontal=True,
                        format_func=lambda days: f"{days} days")
report = get_expiry_report(warning_days, today)
expired = report[report["expiry_status"] == "Expired"]
near = report[report["expiry_status"] == "Near expiry"]

stat_cards([
    {"label": "Expired batches", "value": len(expired), "icon": "⛔", "tone": tone_if(len(expired), "critical"),
     "note": "expiry date reached"},
    {"label": "Expired units", "value": int(expired["quantity_available"].sum()), "icon": "🗑️",
     "tone": tone_if(len(expired), "critical"), "note": "never usable - dispose"},
    {"label": f"Batches expiring within {warning_days} days", "value": len(near), "icon": "⏳",
     "tone": tone_if(len(near), "warning"), "note": "sell these first (FEFO)"},
    {"label": "Near-expiry units", "value": int(near["quantity_available"].sum()), "icon": "📦",
     "tone": tone_if(len(near), "warning"), "note": f"within {warning_days} days"},
])

section("🔴 Expired batches - never usable", tone="critical")
st.caption("A batch is expired on and after its expiry date. Remove it from the shelf and set its quantity to 0 "
           "on the Batch / Inventory page after disposal.")
if len(expired) == 0:
    st.success("No expired stock.")
else:
    st.dataframe(style_table(expired, status_columns=["expiry_status"], days_columns=["days_until_expiry"]),
                 hide_index=True)

section(f"🟠 Near expiry - expiring within {warning_days} days", tone="warning")
if len(near) == 0:
    st.success("No batches are close to expiry.")
else:
    st.dataframe(style_table(near, status_columns=["expiry_status"], days_columns=["days_until_expiry"]),
                 hide_index=True)

alerts = report[report["expiry_status"] != "OK"]
download_csv(alerts, f"medistock_expiry_alerts_{warning_days}days_{today}.csv", "Download expiry alerts as CSV")

# ---------------------------------------------------------------- expiry-aware usable stock
st.divider()
section("Expiry-aware usable stock", "estimate based on the AI forecast and FEFO", tone="ai")
st.caption(ESTIMATE_NOTE)
with st.expander("How is this calculated? (with a worked example)"):
    st.markdown(
        "Not every unit on the shelf will be sold in time. Using the saved AI forecast, the batches are used "
        "in FEFO order (earliest expiry first):\n\n"
        "1. demand before expiry = forecast demand from today up to the day before the batch expires\n"
        "2. demand left = that demand minus what earlier batches already used (so nothing is counted twice)\n"
        "3. expected sellable = the smaller of the batch quantity and the demand left (rounded down)\n"
        "4. at risk = batch quantity minus expected sellable\n\n"
        "**Example** (forecast 10 units per day): Batch A has 100 units and expires in 5 days -> demand before "
        "expiry 50 -> sellable 50, **at risk 50**. Batch B has 200 units and expires in 30 days -> demand 300, "
        "minus the 50 already used = 250 -> sellable 200, at risk 0. **Usable = 250, at risk = 50.**\n\n"
        "**Assumptions:** today counts as a full selling day; days 1-30 use the daily forecast and later days use "
        "the average forecast per day; deliveries, returns and damage are not included; expired stock is never "
        "usable; real sales may differ from the forecast."
    )

summary_rows = []
for label, medicine_id in options.items():
    stock = get_expiry_aware_stock_for_medicine(medicine_id, today)
    if stock["ok"]:
        summary = stock["summary"]
        summary_rows.append({"medicine": label, "recorded_units": summary["recorded_units"],
                             "expired_units": summary["expired_units"], "at_risk_units": summary["at_risk_units"],
                             "usable_units": summary["usable_units"], "note": ""})
    else:
        summary_rows.append({"medicine": label, "recorded_units": None, "expired_units": None,
                             "at_risk_units": None, "usable_units": None, "note": stock["message"]})
summary_table = pd.DataFrame(summary_rows)
st.dataframe(
    style_table(summary_table),
    hide_index=True,
    column_config={
        "usable_units": st.column_config.NumberColumn("usable_units ✅", format="%d"),
        "at_risk_units": st.column_config.NumberColumn("at_risk_units ⚠️", format="%d"),
        "expired_units": st.column_config.NumberColumn("expired_units ⛔", format="%d"),
        "recorded_units": st.column_config.NumberColumn(format="%d"),
    },
)
download_csv(summary_table, f"medistock_usable_stock_{today}.csv", "Download usable-stock summary as CSV")

chosen_label = st.selectbox("Batch details for", list(options.keys()))
stock = get_expiry_aware_stock_for_medicine(options[chosen_label], today)
if not stock["ok"]:
    st.warning(stock["message"])
elif stock["summary"]["recorded_units"] == 0:
    st.info(stock["message"])
else:
    run = stock["run"]
    st.write(
        f"Forecast used: **{run['chosen_model']}**, trained {run['run_date']} (history up to {run['history_end']}). "
        f"Calculation date (today): **{today}**."
    )
    summary = stock["summary"]
    stat_cards([
        {"label": "Recorded units", "value": summary["recorded_units"], "icon": "📦", "tone": "neutral",
         "note": "all batches"},
        {"label": "Expired", "value": summary["expired_units"], "icon": "⛔",
         "tone": tone_if(summary["expired_units"], "critical"), "note": "excluded completely"},
        {"label": "At risk of expiring unsold", "value": summary["at_risk_units"], "icon": "⚠️",
         "tone": tone_if(summary["at_risk_units"], "warning"), "note": "forecast demand too low before expiry"},
        {"label": "Expiry-aware usable", "value": summary["usable_units"], "icon": "✅", "tone": "good",
         "note": "expected to sell in time"},
    ])
    section("Batches in FEFO order", "green = sells in time, amber (striped) = at risk, red = expired")
    bars = []
    detail = stock["detail"]
    for _, batch_row in detail.sort_values("expiry_date").iterrows():
        expired_units = batch_row["quantity"] if batch_row["result"].startswith("Expired") else 0
        bars.append(stock_bar_html(
            batch_row["batch_number"],
            f"{batch_row['quantity']} units · expires {batch_row['expiry_date']} "
            f"({batch_row['days_until_expiry']} days) · forecast demand before expiry "
            f"{batch_row['forecast_demand_before_expiry']}",
            [
                (int(batch_row["expected_sellable"]), "good", "Sells in time", False),
                (int(batch_row["at_risk"]), "warning", "At risk", True),
                (int(expired_units), "critical", "Expired", False),
            ],
        ))
    st.markdown("".join(bars), unsafe_allow_html=True)
    st.dataframe(style_table(detail, status_columns=["result"], days_columns=["days_until_expiry"]),
                 hide_index=True)
