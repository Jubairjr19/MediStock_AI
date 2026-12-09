"""
app.py - the starting point of MediStock AI.

Start the whole application with ONE command (from the project folder):
    streamlit run app.py

This file only builds the sidebar menu. st.navigation() lists every page with a
clear title and icon, grouped into sections; Streamlit then runs the page the user clicks.
The Dashboard (pages/0_Dashboard.py) opens first.

Screens (SRS 3.1):
  Dashboard · Medicine Management · Sales Management · Batch / Inventory Management ·
  Demand Forecasting · Expiry Alerts · Reorder Suggestions · Data and Export
"""

import streamlit as st

navigation = st.navigation(
    {
        "Overview": [
            st.Page("pages/0_Dashboard.py", title="Dashboard", icon=":material/dashboard:", default=True),
        ],
        "Inventory": [
            st.Page("pages/1_Medicine_Management.py", title="Medicine Management", icon=":material/medication:"),
            st.Page("pages/3_Batch_Inventory.py", title="Batch / Inventory", icon=":material/inventory_2:"),
            st.Page("pages/5_Expiry_Alerts.py", title="Expiry Alerts", icon=":material/event_busy:"),
            st.Page("pages/6_Reorder_Suggestions.py", title="Reorder Suggestions", icon=":material/shopping_cart:"),
        ],
        "Sales and AI": [
            st.Page("pages/2_Sales_Management.py", title="Sales Management", icon=":material/receipt_long:"),
            st.Page("pages/4_Demand_Forecasting.py", title="AI Demand Forecasting", icon=":material/insights:"),
        ],
        "Data": [
            st.Page("pages/7_Data_and_Export.py", title="Data and Export", icon=":material/database:"),
        ],
    }
)

# Small brand block under the menu.
st.sidebar.markdown(
    '<div class="ms-brand"><div class="ms-brand-name">💊 MediStock <span>AI</span></div>'
    '<div class="ms-brand-sub">Demand forecasting and expiry-aware inventory<br>CSE 422 · Metropolitan University</div>'
    "</div>",
    unsafe_allow_html=True,
)

navigation.run()
