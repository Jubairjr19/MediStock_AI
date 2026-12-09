"""
pages/1_Medicine_Management.py - add, view, search, update and remove medicines (SRS FR-01).
The page only collects input and shows results; the rules live in modules/medicine.py.
"""

from modules.package_check import stop_if_packages_missing

stop_if_packages_missing()

import streamlit as st  # noqa: E402

from modules import medicine  # noqa: E402
from modules.theme import badge_html, stat_cards  # noqa: E402
from modules.ui import download_csv, remember_message, setup_page, show_remembered_message  # noqa: E402

setup_page("Medicine Management", icon="🧪", subtitle="Medicine records, supplier lead times and safety stock levels")
show_remembered_message()

all_medicines_for_cards = medicine.get_all_medicines()
if len(all_medicines_for_cards) > 0:
    stat_cards([
        {"label": "Medicines", "value": len(all_medicines_for_cards), "icon": "💊", "tone": "neutral",
         "note": "registered"},
        {"label": "Categories", "value": all_medicines_for_cards["category"].nunique(), "icon": "🏷️",
         "tone": "neutral", "note": "different categories"},
        {"label": "Average lead time", "value": f"{all_medicines_for_cards['supplier_lead_time_days'].mean():.1f} days",
         "icon": "🚚", "tone": "neutral", "note": "supplier delivery time"},
        {"label": "Total safety stock", "value": f"{int(all_medicines_for_cards['safety_stock_units'].sum()):,}",
         "icon": "🛡️", "tone": "neutral", "note": "units kept as a buffer"},
    ])
view_tab, add_tab, edit_tab, remove_tab = st.tabs(["View and search", "Add medicine", "Edit medicine",
                                                   "Remove medicine"])

# ---------------------------------------------------------------- view / search
with view_tab:
    search_column, category_column = st.columns([2, 1])
    search_text = search_column.text_input("Search by ID or name", placeholder="e.g. MED001 or Paracetamol")
    category = category_column.selectbox("Category", ["All"] + medicine.get_categories())
    medicines = medicine.get_all_medicines(search_text, category)
    st.caption(f"{len(medicines)} medicine(s) found.")
    st.dataframe(
        medicines, hide_index=True,
        column_config={
            "medicine_id": st.column_config.TextColumn("ID"),
            "medicine_name": st.column_config.TextColumn("Medicine name", width="large"),
            "supplier_lead_time_days": st.column_config.NumberColumn("Lead time (days)"),
            "safety_stock_units": st.column_config.NumberColumn("Safety stock (units)"),
            "unit_price": st.column_config.NumberColumn("Unit price (BDT)", format="%.2f"),
        },
    )
    download_csv(medicines, "medistock_medicines.csv", "Download this list as CSV")

# ---------------------------------------------------------------- add
with add_tab:
    st.write("Fields marked * are required. Lead time and safety stock are used for the reorder point.")
    with st.form("add_medicine_form", clear_on_submit=True):
        column_1, column_2 = st.columns(2)
        new_id = column_1.text_input("Medicine ID *", placeholder="MED010")
        new_name = column_2.text_input("Medicine name *", placeholder="Paracetamol 500mg Tablet (strip)")
        new_category = column_1.text_input("Category *", placeholder="Analgesic")
        new_price = column_2.text_input("Unit price (optional, BDT)", placeholder="12.00")
        new_lead_time = column_1.number_input("Supplier lead time (days) *", min_value=1, value=5, step=1)
        new_safety_stock = column_2.number_input("Safety stock (units) *", min_value=0, value=20, step=1)
        new_notes = st.text_area("Notes (optional)")
        if st.form_submit_button("Add medicine", type="primary", icon=":material/add:"):
            success, message = medicine.add_medicine(new_id, new_name, new_category, new_lead_time,
                                                     new_safety_stock, new_price, new_notes)
            remember_message(success, message)
            st.rerun()

# ---------------------------------------------------------------- edit
with edit_tab:
    all_medicines = medicine.get_all_medicines()
    if len(all_medicines) == 0:
        st.info("No medicines yet.")
    else:
        choices = list(all_medicines["medicine_id"] + " - " + all_medicines["medicine_name"])
        chosen = st.selectbox("Choose a medicine to edit", choices, key="edit_choice")
        chosen_id = chosen.split(" - ")[0]
        current = medicine.get_medicine(chosen_id)
        with st.form(f"edit_form_{chosen_id}"):
            st.text_input("Medicine ID (cannot be changed)", value=current["medicine_id"], disabled=True)
            column_1, column_2 = st.columns(2)
            edit_name = column_1.text_input("Medicine name *", value=current["medicine_name"])
            edit_category = column_2.text_input("Category *", value=current["category"])
            edit_lead_time = column_1.number_input("Supplier lead time (days) *", min_value=1,
                                                   value=int(current["supplier_lead_time_days"]), step=1)
            edit_safety_stock = column_2.number_input("Safety stock (units) *", min_value=0,
                                                      value=int(current["safety_stock_units"]), step=1)
            price_text = "" if current["unit_price"] is None else str(current["unit_price"])
            edit_price = column_1.text_input("Unit price (optional, BDT)", value=price_text)
            edit_notes = st.text_area("Notes (optional)", value=current["notes"] or "")
            if st.form_submit_button("Save changes", type="primary", icon=":material/save:"):
                success, message = medicine.update_medicine(chosen_id, edit_name, edit_category, edit_lead_time,
                                                            edit_safety_stock, edit_price, edit_notes)
                remember_message(success, message)
                st.rerun()

# ---------------------------------------------------------------- remove
with remove_tab:
    all_medicines = medicine.get_all_medicines()
    if len(all_medicines) == 0:
        st.info("No medicines yet.")
    else:
        choices = list(all_medicines["medicine_id"] + " - " + all_medicines["medicine_name"])
        chosen = st.selectbox("Choose a medicine to remove", choices, key="remove_choice")
        chosen_id = chosen.split(" - ")[0]
        sales_count, batch_count = medicine.count_dependent_records(chosen_id)
        st.markdown(
            "Dependent records: "
            + badge_html(f"{sales_count} sales record(s)", "warning" if sales_count else "good") + " "
            + badge_html(f"{batch_count} inventory batch(es)", "warning" if batch_count else "good"),
            unsafe_allow_html=True,
        )
        if sales_count > 0 or batch_count > 0:
            st.warning(
                "This medicine cannot be removed while it has sales records or batches. Removing it would "
                "leave those records without a medicine and would delete sales history used by the AI. "
                "Delete or correct the dependent records first."
            )
        confirm = st.checkbox(f"I want to remove {chosen_id} permanently", key=f"confirm_remove_{chosen_id}")
        if st.button("Remove medicine", disabled=not confirm, icon=":material/delete:"):
            success, message = medicine.delete_medicine(chosen_id)
            remember_message(success, message)
            st.rerun()
