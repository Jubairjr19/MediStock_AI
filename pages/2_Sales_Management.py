"""
pages/2_Sales_Management.py - record, view, import, correct and delete sales (SRS FR-02).

Rules (approved):
 * manual sales can deduct stock with FEFO (on by default)
 * CSV-imported sales are history only and never change stock
 * every rejected CSV row is listed with its exact reason
"""

from modules.package_check import stop_if_packages_missing

stop_if_packages_missing()

from datetime import timedelta  # noqa: E402

import streamlit as st  # noqa: E402

from modules import sales  # noqa: E402
from modules.common import get_today, parse_date  # noqa: E402
from modules.inventory import get_batches  # noqa: E402
from modules.theme import badge_html, stat_cards, tone_columns  # noqa: E402
from modules.ui import (download_csv, medicine_options, remember_message, setup_page,  # noqa: E402
                        show_remembered_message)

setup_page("Sales Management", icon="🧾", subtitle="Record sales with FEFO stock allocation, import history from CSV")
show_remembered_message()

options = medicine_options()
if len(options) == 0:
    st.info("Add medicines first (Medicine Management page).")
    st.stop()

today = get_today()
record_tab, history_tab, import_tab, correct_tab = st.tabs(
    ["Record a sale", "Sales history", "Import CSV", "Correct or delete a sale"]
)

# ---------------------------------------------------------------- record
with record_tab:
    chosen_label = st.selectbox("Medicine", list(options.keys()), key="sale_medicine")
    chosen_id = options[chosen_label]
    batches = get_batches(chosen_id, today)
    sellable = batches[(batches["status"] == "Not expired") & (batches["quantity_available"] > 0)]
    st.markdown(
        f"**FEFO queue** · {badge_html(str(int(sellable['quantity_available'].sum())) + ' sellable units', 'good')} "
        f"in {len(sellable)} batch(es). Units are taken from batch 1 first. Expired batches are never used.",
        unsafe_allow_html=True,
    )
    if len(sellable) > 0:
        chips = []
        for position, (_, batch_row) in enumerate(sellable.sort_values(["expiry_date", "batch_id"]).iterrows(),
                                                  start=1):
            tone = "warning" if batch_row["days_until_expiry"] <= 30 else "good"
            chips.append(
                f'<div class="ms-chip"><span class="ms-chip-order">{position}</span><b>{batch_row["batch_number"]}</b>'
                f'<br>{int(batch_row["quantity_available"])} units · expires {batch_row["expiry_date"]} '
                f'{badge_html(str(batch_row["days_until_expiry"]) + " days", tone)}</div>'
            )
        st.markdown('<div class="ms-chips">' + "".join(chips) + "</div>", unsafe_allow_html=True)
    else:
        st.warning("No sellable stock for this medicine. You can still record the sale as history only "
                   "(untick the FEFO option).")
    with st.form("record_sale_form"):
        column_1, column_2 = st.columns(2)
        sale_date = column_1.date_input("Sale date", value=today, max_value=today)
        quantity = column_2.number_input("Quantity sold (units)", min_value=1, value=1, step=1)
        deduct = st.checkbox("Deduct from stock using FEFO (earliest-expiring batch first)", value=True)
        if st.form_submit_button("Save sale", type="primary", icon=":material/point_of_sale:"):
            success, message = sales.add_manual_sale(sale_date, chosen_id, quantity, deduct)
            remember_message(success, message)
            st.rerun()
    with st.expander("What is FEFO?"):
        st.write(
            "FEFO = First Expiry, First Out. Units are taken from the batch that expires first. "
            "Example: batch A has 30 units and expires first, batch B has 50. A sale of 40 units takes "
            "30 from A and 10 from B. This sells old stock before it expires and reduces waste."
        )

# ---------------------------------------------------------------- history
with history_tab:
    column_1, column_2, column_3, column_4 = st.columns(4)
    filter_label = column_1.selectbox("Medicine", ["All"] + list(options.keys()), key="history_medicine")
    start_date = column_2.date_input("From", value=today - timedelta(days=30), max_value=today, key="history_from")
    end_date = column_3.date_input("To", value=today, max_value=today, key="history_to")
    source_label = column_4.selectbox("Source", ["All", "manual", "csv_import", "sample"])
    filter_id = None if filter_label == "All" else options[filter_label]
    source = None if source_label == "All" else source_label
    history = sales.get_sales(filter_id, start_date, end_date, source)
    stat_cards([
        {"label": "Sales records", "value": f"{len(history):,}", "icon": "🧾", "tone": "neutral",
         "note": f"{start_date} to {end_date}"},
        {"label": "Units sold", "value": f"{int(history['quantity_sold'].sum()):,}", "icon": "📦", "tone": "neutral",
         "note": "in the selected period"},
        {"label": "Sales that took stock (FEFO)", "value": int((history["batches_used"] > 0).sum()), "icon": "🔁",
         "tone": "neutral", "note": "manual sales with batch allocation"},
    ])
    st.dataframe(history, hide_index=True)
    st.caption("batches_used > 0 means the sale took stock from batches (FEFO).")
    download_csv(history, f"medistock_sales_{start_date}_to_{end_date}.csv", "Download sales history as CSV")

# ---------------------------------------------------------------- import
with import_tab:
    st.markdown(
        "**CSV format** - one row per medicine per day (a daily total):\n\n"
        "| column | meaning | example |\n|---|---|---|\n"
        "| sale_date | date in YYYY-MM-DD format, not in the future | 2026-11-01 |\n"
        "| medicine_id | an existing Medicine ID | MED001 |\n"
        "| quantity_sold | whole number, 0 or more | 45 |\n\n"
        "Imported rows are **history only**: they are used for forecasting and never change batch stock. "
        "A row is rejected (with the reason shown) if a value is missing or invalid, the medicine is unknown, "
        "or the same medicine and date appear twice in the file or already exist in the database."
    )
    download_csv(sales.make_csv_template(), "medistock_sales_template.csv", "Download a CSV template")

    if "upload_key" not in st.session_state:
        st.session_state["upload_key"] = 0
    uploaded_file = st.file_uploader("Choose a sales CSV file", type=["csv"],
                                     key=f"sales_upload_{st.session_state['upload_key']}")
    if uploaded_file is not None:
        table, read_error = sales.read_csv_file(uploaded_file)
        if read_error:
            st.error(read_error)
        else:
            valid_rows, rejected_rows, problem = sales.validate_sales_csv(table, today)
            if problem:
                st.error(problem)
            else:
                stat_cards([
                    {"label": "Rows in file", "value": len(table), "icon": "📄", "tone": "neutral", "note": ""},
                    {"label": "Valid rows", "value": len(valid_rows), "icon": "✅", "tone": "good",
                     "note": "will be imported as history"},
                    {"label": "Rejected rows", "value": len(rejected_rows), "icon": "🚫",
                     "tone": "critical" if len(rejected_rows) else "good", "note": "each with a reason below"},
                ])
                if len(rejected_rows) > 0:
                    st.warning("These rows will NOT be imported:")
                    st.dataframe(tone_columns(rejected_rows, ["reason"], "critical"), hide_index=True,
                                 column_config={"reason": st.column_config.TextColumn(width="large")})
                    download_csv(rejected_rows, "medistock_rejected_rows.csv", "Download rejected rows")
                if len(valid_rows) > 0:
                    with st.expander("Preview valid rows"):
                        st.dataframe(valid_rows, hide_index=True)
                    if st.button(f"Import {len(valid_rows)} valid row(s)", type="primary", icon=":material/upload:"):
                        imported = sales.import_valid_rows(valid_rows)
                        remember_message(
                            True,
                            f"Imported {imported} row(s) as history. {len(rejected_rows)} row(s) were rejected. "
                            "Stock was not changed. Retrain the forecast to use the new data.",
                        )
                        st.session_state["upload_key"] = st.session_state["upload_key"] + 1
                        st.rerun()

# ---------------------------------------------------------------- correct / delete
with correct_tab:
    st.write("Find the Sale ID in the Sales history tab.")
    sale_id = st.number_input("Sale ID", min_value=1, step=1, value=None, placeholder="e.g. 5881")
    if sale_id is not None:
        sale = sales.get_sale(int(sale_id))
        if sale is None:
            st.error(f"Sale #{int(sale_id)} was not found.")
        else:
            st.write(f"Sale #{sale['sales_id']}: **{sale['quantity_sold']}** units of **{sale['medicine_id']}** on "
                     f"**{sale['sale_date']}** (source: {sale['source']}).")
            allocations = sales.get_sale_allocations(sale["sales_id"])
            if len(allocations) > 0:
                st.write("Stock taken from these batches (will be returned if the sale is deleted or corrected):")
                st.dataframe(allocations, hide_index=True)
            with st.form(f"correct_form_{sale['sales_id']}"):
                column_1, column_2 = st.columns(2)
                new_date = column_1.date_input("Correct date", value=parse_date(sale["sale_date"]), max_value=today)
                new_quantity = column_2.number_input("Correct quantity", min_value=0,
                                                     value=int(sale["quantity_sold"]), step=1)
                if st.form_submit_button("Save correction", type="primary", icon=":material/save:"):
                    success, message = sales.update_sale(sale["sales_id"], new_date, new_quantity)
                    remember_message(success, message)
                    st.rerun()
            confirm = st.checkbox("I want to delete this sale", key=f"confirm_delete_sale_{sale['sales_id']}")
            if st.button("Delete sale", disabled=not confirm, icon=":material/delete:"):
                success, message = sales.delete_sale(sale["sales_id"])
                remember_message(success, message)
                st.rerun()
