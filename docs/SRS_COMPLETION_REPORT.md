# MediStock AI — SRS v2.0 Requirement Completion Report

Status meanings: **Tested** = implemented and verified by an automated test that passed and/or the recorded
browser check (see TEST_REPORT.md). **Implemented** = present and exercised by the page tests, but with no
dedicated assertion. Nothing below is marked complete without being run.

Verification environment: Linux, Python 3.13, packages exactly as in `requirements.txt`. Windows 11 install files
for every pinned package were confirmed to exist for Python 3.12, **but the app has not been run on Windows by
us** – please confirm on your laptops.

## Functional requirements

| ID | Requirement | Where | Status | Evidence |
|---|---|---|---|---|
| FR-01 | Add medicine | medicine.py, page 1 | Tested | test_add_and_view_medicine, test_add_medicine_through_form |
| FR-01 | Store ID, name, category, inventory settings (lead time, safety stock), optional price/notes | schema.sql | Tested | test_add_and_view_medicine |
| FR-01 | View, search, update, remove | medicine.py, page 1 | Tested | test_search_and_category_filter, test_update_medicine, test_delete_*, test_edit_and_remove_medicine_through_page |
| FR-01 | Prevent invalid/incomplete data | validate_medicine | Tested | test_required_fields_are_validated, test_duplicate_id_and_name_rejected |
| FR-02 | Enter a sale (date, medicine, quantity) | sales.add_manual_sale, page 2 | Tested | test_manual_sale_uses_fefo…, test_record_sale_through_form… |
| FR-02 | Import CSV with documented format | sales.validate_sales_csv / import_valid_rows | Tested | test_csv_import_is_history_only + browser upload check |
| FR-02 | Validate dates, medicine references, non-negative quantity | validate_sales_csv | Tested | test_csv_every_invalid_row_has_a_reason |
| FR-02 | View, correct or remove erroneous entries | get_sales, update_sale, delete_sale | Tested | test_correct_sale_reallocates_stock, test_delete_sale_restores_exact_batches |
| FR-03 | Check missing values, duplicates, invalid dates/quantities | validate_sales_csv | Tested | test_csv_every_invalid_row_has_a_reason |
| FR-03 | Consistent daily dataset | preprocessing.make_daily_series | Tested | test_rows_on_same_day_are_added… |
| FR-03 | Inform when data is insufficient | models.evaluate_models | Tested | test_insufficient_data…, test_forecast_page_explains_short_history |
| FR-03 | No silent replacement without a documented rule | zero-fill + gap warning, shown on screen | Tested | test_longest_gap_is_reported |
| FR-04 | Month, weekday, weekend, season features | features.build_feature_row | Tested | test_calendar_features_for_a_friday_holiday, test_seasons |
| FR-04 | Holidays from an editable calendar | holidays table, page 4 holiday tab | Tested | test_holiday_add_and_remove_through_page, test_calendar_features_for_a_friday_holiday |
| FR-04 | Same features for future dates | one shared function | Tested | test_training_rows_equal_prediction_rows |
| FR-04 | Compare with / without calendar features | 4 variants in forecasting.py | Tested | test_full_pipeline_on_sample_medicine |
| FR-04 | No claim of improvement unless shown | page 4 message based on actual MAE | Implemented | message logic visible in browser check |
| FR-05 | Linear Regression baseline + Random Forest | models.create_model | Tested | test_chronological_split… |
| FR-05 | Chronological split | models.evaluate_models | Tested | test_chronological_split…, test_no_leakage… |
| FR-05 | Calculate and display MAE and RMSE | calculate_metrics, page 4 | Tested | test_metrics_match_hand_calculation |
| FR-05 | Display comparison | page 4 evaluation tab | Tested (browser) | table + chart seen in screenshot |
| FR-05 | RF feature importance | group_feature_importance, page 4 | Tested | importance sums to 1 in test_full_pipeline…; chart seen in browser |
| FR-05 | Readable message on insufficient data / errors | page 4 try/except | Tested | test_forecast_page_explains_short_history |
| FR-06 | Select a medicine | page 4 select box | Tested | test_forecast_page_trains_model |
| FR-06 | 7-day and 30-day estimates | forecasting.py | Tested | test_full_pipeline… (30 values; 7-day = first 7) |
| FR-06 | Table or chart | page 4 | Tested (browser) | screenshot |
| FR-06 | Labelled as estimates | ESTIMATE_NOTE on pages | Implemented | visible on every forecast page |
| FR-06 | Same preparation for training and prediction | build_feature_row | Tested | test_training_rows_equal_prediction_rows |
| FR-07 | Add batch entry | inventory.add_batch | Tested | test_add_batch_and_validation |
| FR-07 | Batch number, medicine, quantity, expiry (+ entry date) | schema + validation | Tested | test_add_batch_and_validation, test_expiry_must_be_after_entry_date |
| FR-07 | Stock per batch and total per medicine | get_batches, get_stock_summary | Tested | test_stock_summary_separates_expired |
| FR-07 | Update batch details/quantities | update_batch | Tested | test_update_batch_to_zero_and_no_negative |
| FR-07 | FEFO for stock usage | plan_fefo_allocation | Tested | test_fefo_* , test_manual_sale_uses_fefo… |
| FR-08 | Identify expired batches | classify_expiry | Tested | test_classify_expiry…, test_expiry_report_on_sample_data |
| FR-08 | Identify near-expiry batches | classify_expiry | Tested | same |
| FR-08 | Configurable 7/15/30-day windows | radio on dashboard and page 5 | Tested | test_expiry_page_warning_periods |
| FR-08 | Show medicine, batch, quantity, expiry | get_expiry_report | Tested | report columns used in test |
| FR-08 | Distinguish expired vs near expiry | separate statuses and tables | Tested | test_classify_expiry… |
| FR-09 | Sellable per batch before expiry | calculate_expiry_aware_stock | Tested | test_worked_example_from_documentation |
| FR-09 | At-risk quantity | same | Tested | same, test_forecast_demand_is_not_counted_twice |
| FR-09 | Usable inventory, not all recorded stock | same | Tested | test_expired_stock_is_never_usable |
| FR-09 | Show assumptions (forecast period, expiry date) | page 5 expander + detail table | Implemented | visible on page 5 |
| FR-09 | Labelled as estimate | page 5 | Implemented | visible |
| FR-10 | Set lead time and safety stock | page 1 edit form | Tested | test_update_medicine |
| FR-10 | Average daily demand from history or selected estimate | reorder.average_daily_demand_* | Tested | test_average_daily_demand_counts_zero_days, test_demand_methods_all_work |
| FR-10 | Reorder point formula | calculate_reorder_point | Tested | test_reorder_point_example_from_srs |
| FR-10 | Show calculation values | page 6 calculation details | Implemented | visible in browser |
| FR-10 | Alert when usable ≤ reorder point | check_alerts | Tested | test_two_separate_alerts, test_reorder_table_on_sample_data |
| FR-11 | Suggested quantity from forecast, safety stock, usable stock | calculate_suggested_quantity | Tested | test_suggested_quantity_* |
| FR-11 | Distinguish reorder point vs quantity | page 6 sections 2 and 4 | Implemented | visible |
| FR-11 | Never order automatically | no ordering code exists; notice on page 6 | Implemented | by design |
| FR-11 | Say when data is missing | build_reorder_row notes | Tested | MED009 "Not calculated" in test_reorder_table_on_sample_data |
| FR-12 | Dashboard counts and alerts | pages/0_Dashboard.py | Tested | test_dashboard_shows_alert_cards |
| FR-12 | Charts for history and forecast | charts.py | Tested (browser) | screenshots |
| FR-12 | Model results and feature importance when available | dashboard table, page 4 | Implemented | visible |
| FR-12 | Navigation to details | st.navigation + page links | Tested (browser) | all 8 pages opened from the menu |
| FR-13 | Export sales, inventory, expiry alerts, forecasts, reorder summary | page 7 + page downloads | Tested | test_data_page_reset_and_export_buttons (buttons present). File contents not opened in a test |
| FR-13 | Clear file names and headings | `medistock_<report>_<date>.csv` | Implemented | |
| FR-14 | Documented sample dataset | sample_data.py, README §8 | Tested | test_sales_are_reproducible…, test_load_sample_data |
| FR-14 | Sample holiday file | data/holidays.csv | Tested | loaded in test_load_sample_data (34 rows) |
| FR-14 | Show when sample data is used | banner on every page | Implemented | visible in screenshots |

## Business rules

| ID | Status | Evidence |
|---|---|---|
| BR-01 Daily demand from a documented, visible period | Tested | test_average_daily_demand_counts_zero_days; period text on page 6 |
| BR-02 Reorder point formula (10×5+20 = 70) | Tested | test_reorder_point_example_from_srs |
| BR-03 Alert when usable ≤ ROP; expired never usable | Tested | test_two_separate_alerts, test_expired_stock_is_never_usable |
| BR-04 Expiry-aware method documented and shown | Tested | test_worked_example_from_documentation; README §10; page 5 |
| BR-05 FEFO, earliest expiry first, valid expiry only | Tested | test_fefo_*, test_manual_sale_uses_fefo_and_skips_expired |
| BR-06 Time-ordered split; metrics from held-out data | Tested | test_chronological_split…, test_no_leakage… |
| BR-07 Quantity separate from ROP, for human review | Tested | test_suggested_quantity_example |

## Non-functional requirements

| ID | Status | How |
|---|---|---|
| NFR-01 Usability | Implemented | consistent design on all pages (modules/theme.py), status colours with labels, explanations, success/error boxes; reviewed in the browser at desktop and phone width |
| NFR-02 Explainability | Implemented | simple functions, comments with numeric examples, viva notes |
| NFR-03 Performance | Tested (this machine) | full test suite ≈ 30 s; training one medicine ≈ 3 s; all 9 ≈ 25 s |
| NFR-04 Reliability | Tested | validation tests; one-transaction sales; pages open with an empty database |
| NFR-05 Data integrity | Tested | foreign-key and CHECK tests; delete blocking |
| NFR-06 Maintainability | Implemented | modules separated from pages; README |
| NFR-07 Portability | Partly verified | Linux: full tests. Windows 11 team laptop: check_setup.py passed and the app opened (2026-12-06); pytest on Windows not yet reported |
| NFR-08 Transparency | Implemented | calculation inputs shown on pages 4–6 |
| NFR-09 Privacy | Implemented | no patient or customer fields; local SQLite file only |

## Acceptance criteria

| AC | Result |
|---|---|
| AC-01 create, view, update, search medicines | Pass |
| AC-02 enter sales, import correct CSV | Pass |
| AC-03 validate errors, report unusable input | Pass |
| AC-04 train LR and RF with sufficient data | Pass |
| AC-05 7/30-day forecasts, MAE/RMSE from chronological test data | Pass |
| AC-06 calendar features consistent for training and prediction | Pass |
| AC-07 batch records with number and expiry | Pass |
| AC-08 distinguish expired vs near expiry | Pass |
| AC-09 expiry-aware usable stock and at-risk stock | Pass |
| AC-10 reorder point with inputs shown | Pass |
| AC-11 alerts on usable stock; threshold vs quantity distinguished | Pass |
| AC-12 dashboard shows inventory, forecast, expiry, reorder info | Pass |
| AC-13 export summaries as CSV | Pass (buttons tested; file contents not opened in a test) |
| AC-14 setup instructions and documented sample data | Pass (README) |

## Approved project decisions

| Decision | Status |
|---|---|
| Low-stock (≤ safety stock) and reorder (≤ ROP) as two separate alerts | Tested |
| CSV sales history-only; manual sales FEFO; restore via sale_allocations | Tested |
| Fictional 2-year dataset ending yesterday, reproducible script | Tested |
| One row per medicine per day; reject file and database duplicates with reasons | Tested |
| Block medicine deletion with dependent records, show counts | Tested |
| Supplier management, unusual-sales detection, 60-day window, 13 pages: out of scope | Not built (agreed) |

## Known limitations and items not fully tested

- On Windows 11 the setup check and app start were confirmed by the team (2026-12-06). The pytest run on Windows
  is still to be reported.
- Batch edit/delete and sale correct/delete forms are tested at module level and render in the page tests, but
  clicking those particular UI buttons was not asserted (the add-batch flow was checked via sample data).
- CSV export file contents were not opened and checked in an automated test (the data comes from tested functions).
- Long-gap rule: importing an isolated old record creates a gap counted as zero sales. A warning is shown, but the
  data is not changed automatically.
