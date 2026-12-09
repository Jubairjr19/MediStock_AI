"""Streamlit page tests: every page opens without errors, and the main buttons work (SRS FR-12, AC-12).

Streamlit's AppTest runs a page like a browser would, without opening a browser.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from database import db
from modules import inventory

PROJECT_FOLDER = Path(__file__).resolve().parent.parent
# app.py opens the Dashboard (pages/0_Dashboard.py) through st.navigation, so the dashboard is tested via app.py.
PAGES = ["app.py"] + sorted(str(path.relative_to(PROJECT_FOLDER)) for path in (PROJECT_FOLDER / "pages").glob("*.py")
                            if not path.name.startswith("0_"))


def open_page(page):
    return AppTest.from_file(str(PROJECT_FOLDER / page), default_timeout=180).run()


def button(app, label):
    for item in app.button:
        if item.label == label:
            return item
    raise AssertionError(f"Button '{label}' not found")


def no_errors(app):
    assert len(app.exception) == 0, [item.value for item in app.exception]


@pytest.mark.parametrize("page", PAGES)
def test_every_page_opens_on_empty_database(fresh_db, page):
    no_errors(open_page(page))


@pytest.mark.parametrize("page", PAGES)
def test_every_page_opens_with_sample_data(sample_db, page):
    app = open_page(page)
    no_errors(app)
    assert len(app.error) == 0, [item.value for item in app.error]


def test_dashboard_loads_sample_data_button(fresh_db):
    app = open_page("app.py")
    button(app, "Load fictional sample data").click().run()
    no_errors(app)
    assert db.count_rows("medicines") == 9


def card_values(app):
    """Read the summary cards (HTML) as {label: value}."""
    import re

    values = {}
    for item in app.markdown:
        for label, value in re.findall(r'ms-card-label">([^<]*)</div><div class="ms-card-value">([^<]*)</div>',
                                       item.value):
            values[label] = value
    return values


def test_dashboard_shows_alert_cards(sample_db):
    app = open_page("app.py")
    values = card_values(app)
    for expected in ["Total medicines", "Total inventory", "Low-stock alerts", "Reorder recommendations",
                     "Expired batches", "Near-expiry batches (≤ 30 days)", "Medicines with a forecast"]:
        assert expected in values
    assert values["Total medicines"] == "9"
    assert values["Expired batches"] == "2"
    assert values["Low-stock alerts"] == "1"
    # card numbers are calculated from the database, not typed in
    from database import db as database
    total = database.read_one("SELECT SUM(quantity_available) AS total FROM batches")["total"]
    assert values["Total inventory"] == f"{total:,}"


def test_dashboard_card_colours_follow_status(sample_db):
    app = open_page("app.py")
    html_text = " ".join(item.value for item in app.markdown)
    # expired batches > 0 -> red (critical) accent on that card
    expired_card = html_text.split("Expired batches")[0].rsplit('class="ms-card"', 1)[1]
    assert "#DC2626" in expired_card


def test_add_medicine_through_form(fresh_db):
    app = open_page("pages/1_Medicine_Management.py")
    for text_input in app.text_input:
        if text_input.label == "Medicine ID *":
            text_input.input("MED500")
        elif text_input.label == "Medicine name *":
            text_input.input("Test Syrup")
        elif text_input.label == "Category *":
            text_input.input("Test")
    button(app, "Add medicine").click().run()
    no_errors(app)
    assert db.read_one("SELECT medicine_name FROM medicines WHERE medicine_id = 'MED500'")["medicine_name"] == \
        "Test Syrup"


def test_record_sale_through_form_deducts_with_fefo(sample_db):
    app = open_page("pages/2_Sales_Management.py")
    app.selectbox(key="sale_medicine").select("MED003 - Cetirizine 10mg Tablet (strip)").run()
    for number_input in app.number_input:
        if number_input.label == "Quantity sold (units)":
            number_input.set_value(35)
    button(app, "Save sale").click().run()
    no_errors(app)
    batches = inventory.get_batches("MED003")
    quantities = dict(zip(batches["batch_number"], batches["quantity_available"]))
    assert quantities == {"CTZ-C01": 0, "CTZ-C02": 15}  # 30 from the earlier-expiring batch, then 5


def test_forecast_page_trains_model(sample_db):
    app = open_page("pages/4_Demand_Forecasting.py")
    app.selectbox(key="forecast_medicine").select("MED004 - Omeprazole 20mg Capsule (strip)").run()
    button(app, "Train models and forecast this medicine").click().run()
    no_errors(app)
    assert db.read_one("SELECT COUNT(*) AS total FROM forecast_runs WHERE medicine_id = 'MED004'")["total"] == 1
    assert any("Forecast created" in item.value for item in app.success)


def test_forecast_page_explains_short_history(sample_db):
    app = open_page("pages/4_Demand_Forecasting.py")
    app.selectbox(key="forecast_medicine").select("MED009 - Vitamin D3 1000 IU Tablet (strip)").run()
    button(app, "Train models and forecast this medicine").click().run()
    no_errors(app)
    assert any("Not enough history" in item.value for item in app.error)


def test_expiry_page_warning_periods(sample_db):
    app = open_page("pages/5_Expiry_Alerts.py")
    for days in [7, 15, 30]:
        app.radio[0].set_value(days).run()
        no_errors(app)


def test_data_page_reset_and_export_buttons(sample_db):
    app = open_page("pages/7_Data_and_Export.py")
    labels = [item.label for item in app.get("download_button")]
    assert any(label.startswith("Sales history") for label in labels)
    assert any(label.startswith("Forecast results") for label in labels)
    assert any(label.startswith("Reorder summary") for label in labels)
    app.checkbox[1].check().run()
    button(app, "Empty the database").click().run()
    no_errors(app)
    assert db.count_rows("medicines") == 0


def test_holiday_add_and_remove_through_page(sample_db):
    from datetime import date

    app = open_page("pages/4_Demand_Forecasting.py")
    app.date_input[0].set_value(date(2030, 1, 1))
    for text_input in app.text_input:
        if text_input.label == "Holiday name":
            text_input.input("Test holiday")
    button(app, "Add holiday").click().run()
    no_errors(app)
    assert db.read_one("SELECT holiday_name FROM holidays WHERE holiday_date = '2030-01-01'")["holiday_name"] == \
        "Test holiday"
    for select in app.selectbox:
        if select.label == "Remove a holiday":
            select.select("2030-01-01 - Test holiday")
    button(app, "Remove selected holiday").click().run()
    no_errors(app)
    assert db.read_one("SELECT COUNT(*) AS total FROM holidays WHERE holiday_date = '2030-01-01'")["total"] == 0


def test_edit_and_remove_medicine_through_page(fresh_db):
    from modules.medicine import add_medicine

    add_medicine("MED700", "Edit me", "Test", 5, 10)
    app = open_page("pages/1_Medicine_Management.py")
    for number_input in app.number_input:
        if number_input.label == "Safety stock (units) *" and number_input.value == 10:
            number_input.set_value(55)
    button(app, "Save changes").click().run()
    no_errors(app)
    assert db.read_one("SELECT safety_stock_units FROM medicines WHERE medicine_id = 'MED700'")[
        "safety_stock_units"] == 55
    for checkbox in app.checkbox:
        if checkbox.label.startswith("I want to remove"):
            checkbox.check()
    app.run()
    button(app, "Remove medicine").click().run()
    no_errors(app)
    assert db.count_rows("medicines") == 0


def test_add_batch_through_page_form(sample_db):
    from datetime import date

    app = open_page("pages/3_Batch_Inventory.py")
    form_select = [select for select in app.selectbox if select.label == "Medicine *"][0]
    form_select.select("MED004 - Omeprazole 20mg Capsule (strip)")
    [text for text in app.text_input if text.label == "Batch number *"][0].input("OMP-NEW")
    [day for day in app.date_input if day.label == "Expiry date *"][0].set_value(date(2030, 1, 1))
    button(app, "Add batch").click().run()
    no_errors(app)
    row = db.read_one("SELECT quantity_available, expiry_date FROM batches WHERE batch_number = 'OMP-NEW'")
    assert row["quantity_available"] == 100 and row["expiry_date"] == "2030-01-01"


def test_delete_sale_through_page_restores_stock(sample_db):
    from modules import sales
    from modules.common import get_today

    sales.add_manual_sale(get_today(), "MED003", 35)
    sale_id = int(sales.get_sales("MED003", source="manual")["sales_id"].iloc[0])
    app = open_page("pages/2_Sales_Management.py")
    [number for number in app.number_input if number.label == "Sale ID"][0].set_value(sale_id).run()
    [box for box in app.checkbox if box.label == "I want to delete this sale"][0].check().run()
    button(app, "Delete sale").click().run()
    no_errors(app)
    batches = inventory.get_batches("MED003")
    assert dict(zip(batches["batch_number"], batches["quantity_available"])) == {"CTZ-C01": 30, "CTZ-C02": 20}
