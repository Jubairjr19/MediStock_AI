-- =====================================================================
-- MediStock AI - database schema (SQLite)
-- Every table uses "IF NOT EXISTS", so running this file again is safe.
-- Dates are stored as TEXT in the format YYYY-MM-DD (for example 2026-12-05).
-- No customer or patient information is stored anywhere.
-- =====================================================================

-- 1. MEDICINES: one row per medicine the pharmacy sells.
CREATE TABLE IF NOT EXISTS medicines (
    medicine_id             TEXT PRIMARY KEY,               -- e.g. MED001
    medicine_name           TEXT NOT NULL UNIQUE,
    category                TEXT NOT NULL,
    supplier_lead_time_days INTEGER NOT NULL CHECK (supplier_lead_time_days >= 1),
    safety_stock_units      INTEGER NOT NULL CHECK (safety_stock_units >= 0),
    unit_price              REAL CHECK (unit_price IS NULL OR unit_price >= 0),
    notes                   TEXT
);

-- 2. SALES: one row per recorded sale (manual) or daily total (CSV import / sample).
--    source = 'manual'      -> entered on the Sales page (may reduce stock with FEFO)
--    source = 'csv_import'  -> historical data from a CSV file (never reduces stock)
--    source = 'sample'      -> fictional demonstration data (never reduces stock)
CREATE TABLE IF NOT EXISTS sales (
    sales_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_date     TEXT    NOT NULL,
    medicine_id   TEXT    NOT NULL REFERENCES medicines(medicine_id),
    quantity_sold INTEGER NOT NULL CHECK (quantity_sold >= 0),
    source        TEXT    NOT NULL CHECK (source IN ('manual', 'csv_import', 'sample'))
);

-- 3. BATCHES: stock is stored batch by batch, each with its own expiry date.
CREATE TABLE IF NOT EXISTS batches (
    batch_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    medicine_id        TEXT    NOT NULL REFERENCES medicines(medicine_id),
    batch_number       TEXT    NOT NULL,
    quantity_available INTEGER NOT NULL CHECK (quantity_available >= 0),
    stock_entry_date   TEXT,
    expiry_date        TEXT    NOT NULL,
    UNIQUE (medicine_id, batch_number)
);

-- 4. SALE_ALLOCATIONS: remembers which batch gave how many units to a manual sale (FEFO).
--    Needed so that deleting or correcting a sale can return the units to the right batch.
CREATE TABLE IF NOT EXISTS sale_allocations (
    allocation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    sales_id      INTEGER NOT NULL REFERENCES sales(sales_id),
    batch_id      INTEGER NOT NULL REFERENCES batches(batch_id),
    quantity      INTEGER NOT NULL CHECK (quantity > 0)
);

-- 5. HOLIDAYS: editable holiday calendar used for the "is_holiday" AI feature.
CREATE TABLE IF NOT EXISTS holidays (
    holiday_date TEXT PRIMARY KEY,
    holiday_name TEXT NOT NULL
);

-- 6. FORECAST_RUNS: one row each time the AI models are trained for a medicine.
--    Saves the test results so other pages can use them without retraining.
CREATE TABLE IF NOT EXISTS forecast_runs (
    run_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    medicine_id         TEXT    NOT NULL REFERENCES medicines(medicine_id),
    run_date            TEXT    NOT NULL,
    chosen_model        TEXT    NOT NULL,
    lr_mae              REAL,
    lr_rmse             REAL,
    rf_mae              REAL,
    rf_rmse             REAL,
    lr_mae_no_calendar  REAL,
    lr_rmse_no_calendar REAL,
    rf_mae_no_calendar  REAL,
    rf_rmse_no_calendar REAL,
    train_rows          INTEGER,
    test_rows           INTEGER,
    history_start       TEXT,
    history_end         TEXT,
    test_start          TEXT,
    top_features        TEXT
);

-- 7. FORECAST_VALUES: the 30 daily forecast values that belong to a run.
CREATE TABLE IF NOT EXISTS forecast_values (
    run_id             INTEGER NOT NULL REFERENCES forecast_runs(run_id),
    forecast_date      TEXT    NOT NULL,
    predicted_quantity REAL    NOT NULL,
    PRIMARY KEY (run_id, forecast_date)
);

-- Indexes make searching by medicine and date faster.
CREATE INDEX IF NOT EXISTS idx_sales_medicine_date ON sales (medicine_id, sale_date);
CREATE INDEX IF NOT EXISTS idx_batches_medicine ON batches (medicine_id);
CREATE INDEX IF NOT EXISTS idx_runs_medicine ON forecast_runs (medicine_id);
