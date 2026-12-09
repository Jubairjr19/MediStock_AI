"""
pages/3_Batch_Inventory.py - batch-wise stock (SRS FR-07).
Stock is shown per batch and as a total per medicine. Expired batches are marked and
never counted as sellable.
"""

from modules.package_check import stop_if_packages_missing

stop_if_packages_missing()

import streamlit as st  # noqa: E402

from modules import inventory  # noqa: E402
from modules.common import get_today, parse_date  # noqa: E402
from modules.theme import stat_cards, style_table, tone_if  # noqa: E402
from modules.ui import (download_csv, medicine_options, remember_message, setup_page,  # noqa: E402
                        show_remembered_message)

setup_page("Batch / Inventory Management", icon="📦", subtitle="Stock is tracked batch by batch, each with its own expiry date")
show_remembered_message()

options = medicine_options()
if len(options) == 0:
    st.info("Add medicines first (Medicine Management page).")
    st.stop()

today = get_today()
summary_for_cards = inventory.get_stock_summary(today)
expired_units_total = int(summary_for_cards["expired_units"].sum())
stat_cards([
    {"label": "Batches", "value": int(summary_for_cards["number_of_batches"].sum()), "icon": "🗂️", "tone": "neutral",
     "note": "recorded stock entries"},
    {"label": "Total recorded units", "value": f"{int(summary_for_cards['total_recorded_units'].sum()):,}",
     "icon": "📦", "tone": "neutral", "note": "all batches"},
    {"label": "Non-expired units", "value": f"{int(summary_for_cards['non_expired_units'].sum()):,}", "icon": "✅",
     "tone": "good", "note": "can still be sold"},
    {"label": "Expired units", "value": f"{expired_units_total:,}", "icon": "⛔",
     "tone": tone_if(expired_units_total, "critical"), "note": "never usable - dispose"},
])
summary_tab, batches_tab, add_tab, edit_tab = st.tabs(
    ["Stock by medicine", "All batches", "Add batch", "Edit or delete batch"]
)

with summary_tab:
    summary = inventory.get_stock_summary(today)
    st.dataframe(
        summary, hide_index=True,
        column_config={
            "non_expired_units": st.column_config.ProgressColumn(
                "non_expired_units", format="%d", min_value=0,
                max_value=max(1, int(summary["total_recorded_units"].max())) if len(summary) else 1),
        },
    )
    st.caption("non_expired_units is not yet 'usable' stock: the Expiry Alerts page estimates how much of it "
               "can really be sold before expiry.")
    download_csv(summary, f"medistock_stock_summary_{today}.csv", "Download stock summary as CSV")

with batches_tab:
    filter_label = st.selectbox("Medicine", ["All"] + list(options.keys()), key="batch_filter")
    filter_id = None if filter_label == "All" else options[filter_label]
    batches = inventory.get_batches(filter_id, today)
    st.dataframe(style_table(batches, days_columns=["days_until_expiry"],
                             status_columns=["status"]), hide_index=True)
    st.caption("Colours: red = expired, amber = expires within 30 days, green = later.")
    st.caption("A batch is expired ON and AFTER its expiry date (conservative rule).")
    download_csv(batches, f"medistock_inventory_batches_{today}.csv", "Download batches as CSV")

with add_tab:
    with st.form("add_batch_form", clear_on_submit=True):
        chosen_label = st.selectbox("Medicine *", list(options.keys()))
        column_1, column_2 = st.columns(2)
        batch_number = column_1.text_input("Batch number *", placeholder="PCM-A03")
        quantity = column_2.number_input("Quantity (units) *", min_value=1, value=100, step=1)
        expiry_date = column_1.date_input("Expiry date *", value=None)
        entry_date = column_2.date_input("Stock entry / purchase date", value=today, max_value=today)
        if st.form_submit_button("Add batch", type="primary", icon=":material/add:"):
            success, message = inventory.add_batch(options[chosen_label], batch_number, quantity, expiry_date,
                                                   entry_date)
            remember_message(success, message)
            st.rerun()

with edit_tab:
    all_batches = inventory.get_batches(today=today)
    if len(all_batches) == 0:
        st.info("No batches yet.")
    else:
        labels = {}
        for _, row in all_batches.iterrows():
            labels[f"#{row['batch_id']} · {row['medicine_id']} · {row['batch_number']} · "
                   f"{row['quantity_available']} units · expires {row['expiry_date']}"] = int(row["batch_id"])
        chosen = st.selectbox("Choose a batch", list(labels.keys()))
        batch = inventory.get_batch(labels[chosen])
        with st.form(f"edit_batch_{batch['batch_id']}"):
            column_1, column_2 = st.columns(2)
            new_number = column_1.text_input("Batch number *", value=batch["batch_number"])
            new_quantity = column_2.number_input("Quantity (units)", min_value=0,
                                                 value=int(batch["quantity_available"]), step=1,
                                                 help="Set to 0 after disposing of expired stock.")
            new_expiry = column_1.date_input("Expiry date *", value=parse_date(batch["expiry_date"]))
            new_entry = column_2.date_input("Stock entry date", value=parse_date(batch["stock_entry_date"]),
                                            max_value=today)
            if st.form_submit_button("Save changes", type="primary", icon=":material/save:"):
                success, message = inventory.update_batch(batch["batch_id"], new_number, new_quantity, new_expiry,
                                                          new_entry)
                remember_message(success, message)
                st.rerun()
        confirm = st.checkbox("I want to delete this batch", key=f"confirm_delete_batch_{batch['batch_id']}")
        if st.button("Delete batch", disabled=not confirm, icon=":material/delete:"):
            success, message = inventory.delete_batch(batch["batch_id"])
            remember_message(success, message)
            st.rerun()
