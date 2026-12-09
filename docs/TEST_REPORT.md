# MediStock AI — Testing Report

**Date of final run:** 2026-12-06 (after the visual design update; first version tested 2026-12-05)
**How it was run:** the final project ZIP was extracted into an empty folder, a new virtual environment was created,
and only `requirements.txt` was installed. Then `python check_setup.py` and `python -m pytest` were run, and
`streamlit run app.py` was started and used in a real browser (Chrome, automated with Playwright).
**Environment:** Linux, Python 3.13, streamlit 1.68.0, pandas 3.0.5, numpy 2.5.3, scikit-learn 1.9.1,
matplotlib 3.11.2, pytest 9.1.1.

> **Windows 11:** `check_setup.py` passed and the app started on a team laptop (2026-12-06). `python -m pytest` has not been reported from Windows yet.
> Earlier note: We confirmed that Windows install files (wheels) exist for
> every pinned package on Python 3.12, but we could not run Windows itself. Please run `python check_setup.py` and
> `python -m pytest` on your laptops and record the result in the table at the end.

## 1. Summary

| Check | Result |
|---|---|
| `python check_setup.py` (clean install) | PASS — "setup is complete" |
| Automated tests (`python -m pytest`) | **93 passed, 0 failed** (about 40 s) |
| Static check (pyflakes: undefined names, unused imports) | PASS — no findings |
| Search for unfinished code (TODO, FIXME, NotImplemented, empty `pass`) | none found |
| `streamlit run app.py` on the clean copy, default `medistock.db` | PASS — server started, database file created |
| Browser demo workflow (below) | PASS — 0 page exceptions, 0 JavaScript errors |

## 2. Browser check of the demo workflow (clean copy, real browser)

| Step | Observed result |
|---|---|
| Open the app with an empty database | "The database is empty" message and the **Load fictional sample data** button shown |
| Load sample data | "Loaded 9 fictional medicines …" |
| Train all forecasts | "Forecasts created for 8 of 9 medicines" (MED009 correctly refused: 40 days of history) |
| Dashboard cards | Medicines 9 · Total recorded stock 4240 · Usable 3577 · At risk 413 · Low-stock alerts 1 · Reorder alerts 3 · Expired batches 2 · Near-expiry (≤ 30 days) 4 |
| Record a sale of 35 × MED003 | "Stock taken by FEFO: 30 from CTZ-C01, 5 from CTZ-C02" (earliest expiry first) |
| Open every page from the menu | 0 exceptions on all 8 pages |
| CSV upload of `data/sample_invalid_sales.csv` (earlier browser run) | "Rows in file: 11 · valid: 2 · rejected: 9"; the 2 rows were saved with source `csv_import`; stock unchanged |
| Model evaluation tab after training | 4-model MAE/RMSE table, comparison chart, actual-vs-predicted chart and feature importance chart displayed |

The card numbers depend on the date the sample data is loaded (the history always ends yesterday), so they may
differ slightly on another day.

## 3. Final testing checklist (from the project brief)

| # | Item | Result | Tests |
|---|---|---|---|
| 1 | Add, edit, search, remove medicines | Pass | test_medicine.py (7), test_add_medicine_through_form, test_edit_and_remove_medicine_through_page |
| 2 | Enter sales records | Pass | test_manual_sale_*, test_record_sale_through_form_deducts_with_fefo |
| 3 | Import valid CSV | Pass | test_csv_import_is_history_only + browser upload |
| 4 | Handle invalid CSV | Pass | test_csv_missing_column, test_csv_every_invalid_row_has_a_reason, test_example_invalid_file_in_data_folder |
| 5 | Train both models | Pass | test_chronological_split…, test_full_pipeline_on_sample_medicine, test_forecast_page_trains_model |
| 6 | MAE and RMSE correct | Pass | test_metrics_match_hand_calculation (1.0 / 1.29), metrics recomputed from the test table |
| 7 | 7- and 30-day forecasts | Pass | test_full_pipeline_on_sample_medicine, test_day_by_day_forecast… |
| 8 | Calendar features consistent | Pass | test_training_rows_equal_prediction_rows |
| 9 | Record batches | Pass | test_add_batch_and_validation |
| 10 | Detect expired stock | Pass | test_classify_expiry…, test_expired_rule_is_on_and_after_expiry_date |
| 11 | Detect near-expiry stock | Pass | test_classify_expiry_with_each_warning_period, test_expiry_page_warning_periods |
| 12 | Expiry-aware usable stock | Pass | test_worked_example_from_documentation (250 / 50), test_forecast_demand_is_not_counted_twice |
| 13 | FEFO allocation | Pass | test_fefo_*, test_manual_sale_uses_fefo_and_skips_expired |
| 14 | Reorder points | Pass | test_reorder_point_example_from_srs (70) |
| 15 | Reorder alerts | Pass | test_two_separate_alerts, test_reorder_table_on_sample_data |
| 16 | Suggested reorder quantities | Pass | test_suggested_quantity_example (120) |
| 17 | Dashboard information | Pass | test_dashboard_shows_alert_cards + browser |
| 18 | CSV export | Pass (partly) | export buttons present (test_data_page_reset_and_export_buttons); downloaded file contents were not opened in a test |

## 4. Model results on the fictional sample data (actual run)

History 2024-12-05 to 2026-12-04 · 578 training days · 145 test days from 2026-07-13 · MAE/RMSE in units per day,
from the held-out test period, tested in 30-day day-by-day blocks.

| Medicine | LR MAE | LR RMSE | RF MAE | RF RMSE | LR MAE (no cal.) | RF MAE (no cal.) | Chosen | 7-day | 30-day |
|---|---|---|---|---|---|---|---|---|---|
| MED001 | 6.49 | 8.14 | 6.29 | 7.86 | 7.86 | 7.58 | Random Forest (with calendar) | 350 | 1487 |
| MED002 | 4.04 | 4.94 | 4.22 | 5.28 | 4.74 | 5.25 | Linear Regression (with calendar) | 72 | 304 |
| MED003 | 3.22 | 3.96 | 3.22 | 3.93 | 3.44 | 3.42 | Random Forest (with calendar) | 100 | 424 |
| MED004 | 4.22 | 5.22 | 4.31 | 5.28 | 4.66 | 5.09 | Linear Regression (with calendar) | 141 | 589 |
| MED005 | 3.43 | 4.16 | 3.52 | 4.22 | 3.58 | 3.75 | Linear Regression (with calendar) | 105 | 447 |
| MED006 | 4.25 | 5.42 | 4.43 | 5.59 | 5.09 | 5.08 | Linear Regression (with calendar) | 216 | 909 |
| MED007 | 1.76 | 2.26 | 1.78 | 2.30 | 1.91 | 1.91 | Linear Regression (with calendar) | 57 | 236 |
| MED008 | 2.56 | 3.26 | 2.62 | 3.35 | 2.93 | 4.35 | Linear Regression (with calendar) | 124 | 521 |
| MED009 | — | — | — | — | — | — | not trained: 40 days of history (67 needed) | — | — |

Interpretation:

- Linear Regression had the lower MAE for 6 of 8 medicines, so Random Forest was not better here.
- Calendar features lowered the best MAE for every medicine. However, the fictional generator itself contains
  weekday, season and holiday effects, so this is **not evidence about real pharmacy data**.
- These numbers come from fictional data and change with the loading date.

## 5. Not tested / known limitations

- Windows 11 execution (see the top of this report).
- Downloaded CSV contents: the reorder-summary download was opened and checked in the browser test (10 rows, correct columns). The other exports were not opened.
- UI clicks for batch edit/delete and sale correction were not automated. Their logic is covered by module tests.
  Adding a batch and deleting a sale through the pages ARE tested (test_add_batch_through_page_form,
  test_delete_sale_through_page_restores_stock).
- AppTest cannot use the file-upload widget, so the CSV upload UI was checked in the real browser instead.
- Performance was only measured on our machine: training one medicine ≈ 3 s, all nine ≈ 25 s.

## 6b. Visual design update (2026-12-06)

What changed: a colour theme (`.streamlit/config.toml`), a new display-only module `modules/theme.py`, restyled
charts (`modules/charts.py`), grouped sidebar navigation (`app.py`) and page layouts (`pages/*.py`).

| Check | Result |
|---|---|
| Database schema, ML code and inventory/sales/expiry/reorder/sample-data modules | byte-for-byte **unchanged** (MD5 compared with the pre-redesign copy) |
| All earlier tests | still pass |
| New tests | dashboard card values come from the database; expired card is red when expired stock exists; add batch through the page form; delete a sale through the page and stock is restored |
| Every page in a real browser (desktop 1440 px) | 8/8 open, 0 exceptions, 0 JavaScript errors |
| Phone width (390 px) | cards stack into one column, header wraps, no overflow |
| Browser flow on the new design | load sample data → train all (8/9) → add medicine → FEFO sale 30+5 → CSV import (2 valid, 9 rejected) → forecast and model-evaluation cards → expiry FEFO bars → reorder gauge → reorder CSV downloaded and opened: all PASS |
| Chart colours | model lines (teal vs blue) checked for colour-blind separation; the amber at-risk segment also uses a hatch pattern |

## 6. Results on your laptops (fill in)

| Laptop | check_setup.py | pytest result | app opens | Tested by |
|---|---|---|---|---|
| Windows 11 team laptop (Python 3.12) | PASS (2026-12-06, output shared in chat) | not yet run | yes (http://localhost:8501) | |
| Iqtidar Rashid Mahi | | | | |
| Jubair Hussain | | | | |

## 7. Full list of automated tests (final run)

### Streamlit pages (AppTest) — `tests/test_app_pages.py` (29/29 passed)

- ✅ `test_every_page_opens_on_empty_database[app.py]`
- ✅ `test_every_page_opens_on_empty_database[pages/1_Medicine_Management.py]`
- ✅ `test_every_page_opens_on_empty_database[pages/2_Sales_Management.py]`
- ✅ `test_every_page_opens_on_empty_database[pages/3_Batch_Inventory.py]`
- ✅ `test_every_page_opens_on_empty_database[pages/4_Demand_Forecasting.py]`
- ✅ `test_every_page_opens_on_empty_database[pages/5_Expiry_Alerts.py]`
- ✅ `test_every_page_opens_on_empty_database[pages/6_Reorder_Suggestions.py]`
- ✅ `test_every_page_opens_on_empty_database[pages/7_Data_and_Export.py]`
- ✅ `test_every_page_opens_with_sample_data[app.py]`
- ✅ `test_every_page_opens_with_sample_data[pages/1_Medicine_Management.py]`
- ✅ `test_every_page_opens_with_sample_data[pages/2_Sales_Management.py]`
- ✅ `test_every_page_opens_with_sample_data[pages/3_Batch_Inventory.py]`
- ✅ `test_every_page_opens_with_sample_data[pages/4_Demand_Forecasting.py]`
- ✅ `test_every_page_opens_with_sample_data[pages/5_Expiry_Alerts.py]`
- ✅ `test_every_page_opens_with_sample_data[pages/6_Reorder_Suggestions.py]`
- ✅ `test_every_page_opens_with_sample_data[pages/7_Data_and_Export.py]`
- ✅ `test_dashboard_loads_sample_data_button`
- ✅ `test_dashboard_shows_alert_cards`
- ✅ `test_dashboard_card_colours_follow_status`
- ✅ `test_add_medicine_through_form`
- ✅ `test_record_sale_through_form_deducts_with_fefo`
- ✅ `test_forecast_page_trains_model`
- ✅ `test_forecast_page_explains_short_history`
- ✅ `test_expiry_page_warning_periods`
- ✅ `test_data_page_reset_and_export_buttons`
- ✅ `test_holiday_add_and_remove_through_page`
- ✅ `test_edit_and_remove_medicine_through_page`
- ✅ `test_add_batch_through_page_form`
- ✅ `test_delete_sale_through_page_restores_stock`

### Database — `tests/test_database.py` (4/4 passed)

- ✅ `test_all_tables_are_created`
- ✅ `test_initialization_can_run_twice`
- ✅ `test_foreign_key_blocks_sale_for_unknown_medicine`
- ✅ `test_negative_quantity_is_blocked_by_database`

### Expiry and usable stock — `tests/test_expiry.py` (7/7 passed)

- ✅ `test_classify_expiry_with_each_warning_period`
- ✅ `test_worked_example_from_documentation`
- ✅ `test_expired_stock_is_never_usable`
- ✅ `test_forecast_demand_is_not_counted_twice`
- ✅ `test_flat_rate_used_after_30_day_forecast`
- ✅ `test_no_forecast_gives_warning_not_a_number`
- ✅ `test_expiry_report_on_sample_data`

### Calendar and lag features — `tests/test_features.py` (6/6 passed)

- ✅ `test_seasons`
- ✅ `test_calendar_features_for_a_friday_holiday`
- ✅ `test_lag_features_only_use_past_days`
- ✅ `test_without_calendar_has_only_lag_columns`
- ✅ `test_training_rows_equal_prediction_rows`
- ✅ `test_grouped_importance_adds_one_hot_columns`

### Batches and FEFO — `tests/test_inventory.py` (9/9 passed)

- ✅ `test_fefo_takes_earliest_expiry_first`
- ✅ `test_fefo_uses_only_one_batch_when_enough`
- ✅ `test_fefo_refuses_more_than_available`
- ✅ `test_add_batch_and_validation`
- ✅ `test_expiry_must_be_after_entry_date`
- ✅ `test_adding_expired_batch_warns`
- ✅ `test_expired_rule_is_on_and_after_expiry_date`
- ✅ `test_update_batch_to_zero_and_no_negative`
- ✅ `test_stock_summary_separates_expired`

### Medicine management — `tests/test_medicine.py` (7/7 passed)

- ✅ `test_add_and_view_medicine`
- ✅ `test_required_fields_are_validated`
- ✅ `test_duplicate_id_and_name_rejected`
- ✅ `test_update_medicine`
- ✅ `test_search_and_category_filter`
- ✅ `test_delete_blocked_with_dependent_records`
- ✅ `test_delete_allowed_without_dependents`

### Model training and evaluation — `tests/test_models.py` (7/7 passed)

- ✅ `test_metrics_match_hand_calculation`
- ✅ `test_chronological_split_and_metrics_from_test_data_only`
- ✅ `test_no_leakage_changing_test_days_does_not_change_trained_model`
- ✅ `test_insufficient_data_gives_readable_error`
- ✅ `test_day_by_day_forecast_is_non_negative_and_full_length`
- ✅ `test_full_pipeline_on_sample_medicine`
- ✅ `test_pipeline_refuses_short_history`

### Preprocessing — `tests/test_preprocessing.py` (4/4 passed)

- ✅ `test_rows_on_same_day_are_added_and_gaps_become_zero`
- ✅ `test_unsorted_input_is_put_in_date_order`
- ✅ `test_empty_history`
- ✅ `test_longest_gap_is_reported`

### Reorder calculations — `tests/test_reorder.py` (7/7 passed)

- ✅ `test_reorder_point_example_from_srs`
- ✅ `test_suggested_quantity_example`
- ✅ `test_suggested_quantity_never_negative_and_rounds_up`
- ✅ `test_two_separate_alerts`
- ✅ `test_average_daily_demand_counts_zero_days`
- ✅ `test_reorder_table_on_sample_data`
- ✅ `test_demand_methods_all_work`

### Sales and CSV import — `tests/test_sales.py` (10/10 passed)

- ✅ `test_manual_sale_uses_fefo_and_skips_expired`
- ✅ `test_sale_larger_than_usable_stock_is_blocked_and_nothing_saved`
- ✅ `test_sale_without_deduction_keeps_stock`
- ✅ `test_delete_sale_restores_exact_batches`
- ✅ `test_correct_sale_reallocates_stock`
- ✅ `test_manual_sale_validation`
- ✅ `test_csv_missing_column`
- ✅ `test_csv_every_invalid_row_has_a_reason`
- ✅ `test_csv_import_is_history_only`
- ✅ `test_example_invalid_file_in_data_folder`

### Sample data — `tests/test_sample_data.py` (3/3 passed)

- ✅ `test_sales_are_reproducible_and_end_yesterday`
- ✅ `test_short_history_medicine_has_40_days`
- ✅ `test_load_sample_data`
