"""Medicine management (SRS FR-01, AC-01) and safe deletion (approved decision 5)."""

from conftest import add_test_medicine
from modules import inventory, medicine, sales


def test_add_and_view_medicine(fresh_db):
    success, _ = medicine.add_medicine("med001", "Paracetamol", "Analgesic", 3, 100, "12.5", "note")
    assert success
    stored = medicine.get_medicine("MED001")  # ID is stored in upper case
    assert stored["medicine_name"] == "Paracetamol"
    assert stored["supplier_lead_time_days"] == 3
    assert stored["safety_stock_units"] == 100
    assert stored["unit_price"] == 12.5


def test_required_fields_are_validated(fresh_db):
    success, message = medicine.add_medicine("", "", "", 0, -1, "-3")
    assert not success
    for text in ["Medicine ID is required", "Medicine name is required", "Category is required",
                 "lead time", "Safety stock", "Unit price cannot be negative"]:
        assert text in message


def test_duplicate_id_and_name_rejected(fresh_db):
    add_test_medicine("MED100")
    success, message = medicine.add_medicine("MED100", "Other", "Test", 5, 10)
    assert not success and "already exists" in message
    success, message = medicine.add_medicine("MED101", "Test medicine MED100", "Test", 5, 10)
    assert not success and "already exists" in message


def test_update_medicine(fresh_db):
    add_test_medicine("MED100")
    success, _ = medicine.update_medicine("MED100", "New name", "New cat", 9, 33, "", "updated")
    assert success
    stored = medicine.get_medicine("MED100")
    assert stored["medicine_name"] == "New name"
    assert stored["supplier_lead_time_days"] == 9
    assert stored["unit_price"] is None


def test_search_and_category_filter(fresh_db):
    medicine.add_medicine("MED001", "Paracetamol", "Analgesic", 3, 10)
    medicine.add_medicine("MED002", "ORS", "Electrolyte", 3, 10)
    assert len(medicine.get_all_medicines("para")) == 1
    assert len(medicine.get_all_medicines("MED00")) == 2
    assert len(medicine.get_all_medicines("", "Electrolyte")) == 1


def test_delete_blocked_with_dependent_records(fresh_db):
    add_test_medicine("MED100")
    inventory.add_batch("MED100", "B1", 50, "2099-01-01")
    sales.add_manual_sale("2026-01-01", "MED100", 5, deduct_stock=False)
    success, message = medicine.delete_medicine("MED100")
    assert not success
    assert "1 sales record(s)" in message and "1 inventory batch(es)" in message
    assert medicine.get_medicine("MED100") is not None


def test_delete_allowed_without_dependents(fresh_db):
    add_test_medicine("MED100")
    success, _ = medicine.delete_medicine("MED100")
    assert success
    assert medicine.get_medicine("MED100") is None
