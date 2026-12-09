"""
pages/6_Reorder_Suggestions.py - reorder point, alerts and suggested quantities
(SRS FR-10, FR-11, BR-01, BR-02, BR-03, BR-07). Nothing is ever ordered automatically.
"""

from modules.package_check import stop_if_packages_missing

stop_if_packages_missing()

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from modules import charts  # noqa: E402
from modules.common import get_today  # noqa: E402
from modules.reorder import DEFAULT_ORDER_CYCLE_DAYS, DEMAND_METHODS, build_reorder_table  # noqa: E402
from modules.theme import STATUS_TONES, badge_html, gauge_html, section, stat_cards, style_table, tone_if  # noqa: E402
from modules.ui import ESTIMATE_NOTE, download_csv, setup_page, show_chart  # noqa: E402

setup_page("Reorder Suggestions", icon="🛒", subtitle="When to reorder (reorder point) and how much (suggested quantity) - for human review")
st.info("MediStock AI never places an order. Every suggestion below must be reviewed by the pharmacy user.",
        icon=":material/verified_user:")
st.caption(ESTIMATE_NOTE)

today = get_today()
column_1, column_2 = st.columns(2)
demand_method = column_1.selectbox("Average daily demand is calculated from", DEMAND_METHODS)
order_cycle = column_2.number_input("Order cycle (days until the next planned order)", min_value=1, max_value=180,
                                    value=DEFAULT_ORDER_CYCLE_DAYS, step=1)
st.caption("Change a medicine's supplier lead time or safety stock on the Medicine Management page.")

table = build_reorder_table(demand_method, order_cycle, today)
if len(table) == 0:
    st.info("Add medicines first.")
    st.stop()

low_stock_count = int((table["low_stock_alert"] == "Yes").sum())
reorder_count = int((table["reorder_alert"] == "Yes").sum())
stat_cards([
    {"label": "Low-stock alerts (usable ≤ safety stock)", "value": low_stock_count, "icon": "📉",
     "tone": tone_if(low_stock_count, "warning"), "note": "most urgent"},
    {"label": "Reorder alerts (usable ≤ reorder point)", "value": reorder_count, "icon": "🛒",
     "tone": tone_if(reorder_count, "warning"), "note": "time to place an order"},
    {"label": "Healthy (OK)", "value": int((table["status"] == "OK").sum()), "icon": "✅", "tone": "good",
     "note": "above the reorder point"},
    {"label": "Not calculated", "value": int((table["status"] == "Not calculated").sum()), "icon": "❔",
     "tone": "neutral", "note": "missing forecast or history"},
])

st.dataframe(
    style_table(table[["medicine_id", "medicine_name", "status", "average_daily_demand", "supplier_lead_time_days",
                       "safety_stock_units", "reorder_point", "usable_units", "suggested_order_quantity", "notes"]],
                status_columns=["status"]),
    hide_index=True,
    column_config={"status": st.column_config.TextColumn(width="medium"),
                   "suggested_order_quantity": st.column_config.NumberColumn("suggested order qty (review)")},
)
download_csv(table, f"medistock_reorder_summary_{today}.csv", "Download reorder summary as CSV")

if table["usable_units"].notna().any():
    with st.container(border=True):
        show_chart(charts.stock_status_chart(table))

section("Calculation details", "step by step, with the real numbers")
labels = list(table["medicine_id"] + " - " + table["medicine_name"])
chosen = st.selectbox("Show the full calculation for", labels)
row = table.iloc[labels.index(chosen)]

if not pd.isna(row["usable_units"]) and not pd.isna(row["reorder_point"]):
    status_tone = STATUS_TONES.get(row["status"], "neutral")
    st.markdown("Status: " + badge_html(row["status"]), unsafe_allow_html=True)
    stat_cards([
        {"label": "Current usable stock", "value": int(row["usable_units"]), "icon": "📦", "tone": status_tone,
         "note": "expiry-aware estimate"},
        {"label": "Safety stock", "value": int(row["safety_stock_units"]), "icon": "🛡️", "tone": "neutral",
         "note": "buffer for surprises"},
        {"label": "Reorder point", "value": f"{row['reorder_point']:g}", "icon": "🎯", "tone": "neutral",
         "note": "reorder at or below this"},
        {"label": "Suggested reorder quantity", "value": int(row["suggested_order_quantity"]), "icon": "🛒",
         "tone": "warning" if row["reorder_alert"] == "Yes" else "ai", "note": "for review - never ordered automatically"},
    ])
    st.markdown(gauge_html(int(row["usable_units"]), int(row["safety_stock_units"]), float(row["reorder_point"]),
                           status_tone), unsafe_allow_html=True)
    st.caption("The bar is the usable stock. Below the reorder-point marker a reorder alert is raised; "
               "below the safety-stock marker it is also a low-stock alert.")

st.markdown("**1. Average daily demand** (" + demand_method + ")")
if pd.isna(row["average_daily_demand"]):
    st.warning(row["notes"])
else:
    st.write(f"Period: {row['demand_period']} -> **{row['average_daily_demand']} units per day**")
    st.markdown("**2. Reorder point - WHEN to reorder**")
    st.code(
        f"Reorder Point = (Average Daily Demand x Supplier Lead Time) + Safety Stock\n"
        f"              = ({row['average_daily_demand']} x {row['supplier_lead_time_days']}) + "
        f"{row['safety_stock_units']}\n"
        f"              = {row['reorder_point']} units"
    )
    st.markdown("**3. Expiry-aware usable stock and alerts**")
    if pd.isna(row["usable_units"]):
        st.warning(row["notes"])
    else:
        st.code(
            f"Recorded units        = {int(row['recorded_units'])}\n"
            f"- expired units       = {int(row['expired_units'])}\n"
            f"- at-risk units       = {int(row['at_risk_units'])}\n"
            f"= usable units        = {int(row['usable_units'])}\n\n"
            f"Reorder alert   : usable {int(row['usable_units'])} <= reorder point {row['reorder_point']} ? "
            f"{row['reorder_alert']}\n"
            f"Low-stock alert : usable {int(row['usable_units'])} <= safety stock {row['safety_stock_units']} ? "
            f"{row['low_stock_alert']}"
        )
        st.markdown("**4. Suggested order quantity - HOW MUCH to reorder**")
        st.code(
            f"Replenishment period = lead time + order cycle = {row['supplier_lead_time_days']} + {order_cycle} "
            f"= {row['replenishment_period_days']} days\n"
            f"Forecast demand in that period = {row['forecast_demand_in_period']} units\n"
            f"Suggested = demand + safety stock - usable stock (never below 0, rounded up)\n"
            f"          = {row['forecast_demand_in_period']} + {row['safety_stock_units']} - "
            f"{int(row['usable_units'])}\n"
            f"          = {int(row['suggested_order_quantity'])} units  (for review only)"
        )
        st.caption("The reorder point is a trigger level; the suggested quantity is the amount. Days after the "
                   "30-day forecast use the average forecast per day.")
if row["notes"]:
    st.caption("Notes: " + row["notes"])
