# MediStock_AI

**AI-Based Medicine Demand Forecasting and Expiry-Aware Inventory Management System.**

Metropolitan University · Department of CSE · Artificial Intelligence Lab Academic Project (CSE 422) · 
Project Team Members: **Iqtidar Rashid Mahi** (241-115-243) · **Md. Jubair Hossain** (241-115-247)

MediStock AI is a local Python + Streamlit application for a small pharmacy. It keeps medicines, sales and
batch-wise stock in SQLite. It trains **Linear Regression** and **Random Forest** models on daily sales to
forecast the next **7 and 30 days**. It then uses that forecast to estimate how much stock can really be sold
before it expires. That **expiry-aware usable stock** drives the reorder alerts and the suggested order
quantities.

> MediStock AI is an inventory-planning tool. It does **not** give medical diagnosis, medicine recommendations,
> dosage or treatment advice. Forecasts are **estimates**, not guaranteed sales. The included data is
> **fictional** demonstration data.

---

## 1. Objectives

1. Manage medicine records, sales history and batch-wise stock.
2. Clean and prepare historical sales for machine learning.
3. Train and honestly compare Linear Regression and Random Forest using MAE and RMSE on held-out data.
4. Forecast demand for the next 7 and 30 days, using calendar features (month, weekday, weekend, holiday, season).
5. Track expiry dates, show expired and near-expiry stock (7/15/30-day windows).
6. Estimate expiry-aware usable stock with FEFO and show stock at risk of expiring unsold.
7. Calculate reorder points, raise low-stock and reorder alerts, and suggest order quantities for human review.
8. Show everything in a Streamlit dashboard and export summaries as CSV.

## 2. Main features (screens)

| Screen | What you can do |
|---|---|
| **Dashboard** | Summary cards, low-stock / reorder / expiry alerts, sales and stock-status charts, forecast summary, links |
| **Medicine Management** | Add, view, search, filter by category, edit, remove (blocked while records depend on it) |
| **Sales Management** | Record a sale (FEFO stock deduction), sales history with filters, CSV import with a reason for every rejected row, correct or delete a sale (stock is restored) |
| **Batch / Inventory** | Stock per medicine and per batch, add / edit / delete batches |
| **Demand Forecasting** | Train both models, 7- and 30-day forecasts, model comparison (with and without calendar features), actual-vs-predicted chart, Random Forest feature importance, sales exploration, editable holiday calendar |
| **Expiry Alerts** | Expired and near-expiry batches (7/15/30 days), expiry-aware usable stock per medicine and per batch |
| **Reorder Suggestions** | Average daily demand (chosen period shown), reorder point formula with the real numbers, alerts, suggested quantity |
| **Data and Export** | Load fictional sample data, empty the database, data-quality overview, CSV exports |

## 3. Technologies

| Technology | Used for |
|---|---|
| Python 3.12 | all application logic |
| Streamlit | web user interface |
| Pandas, NumPy | tables, dates, daily aggregation, calculations |
| Scikit-learn | `LinearRegression`, `RandomForestRegressor`, MAE / RMSE |
| Matplotlib | all charts |
| SQLite (built into Python) | database file `medistock.db` |
| CSV | sales import and report export |
| pytest | automated tests |

## 4. Folder structure

```
MediStock_AI/
├── app.py                      # START HERE: builds the sidebar menu (streamlit run app.py)
├── check_setup.py              # checks Python, packages and SQLite
├── requirements.txt            # exact package versions
├── pytest.ini                  # test settings
├── README.md
├── .streamlit/config.toml      # colour theme (navy, teal, light grey), navy sidebar
├── database/
│   ├── schema.sql              # CREATE TABLE statements (7 tables)
│   └── db.py                   # connect, initialise, read and write
├── modules/                    # business logic (no Streamlit code except ui.py)
│   ├── common.py               # date and number helpers (one date format: YYYY-MM-DD)
│   ├── medicine.py             # FR-01 medicine records + safe deletion
│   ├── sales.py                # FR-02 manual sales (FEFO), corrections, CSV validation/import
│   ├── inventory.py            # FR-07 batches, FEFO allocation, expired rule
│   ├── expiry.py               # FR-08/09 expiry status + expiry-aware usable stock
│   ├── reorder.py              # FR-10/11 average demand, reorder point, alerts, suggested quantity
│   ├── sample_data.py          # FR-14 fictional data generator + loader
│   ├── charts.py               # all Matplotlib charts
│   ├── theme.py                # visual design: CSS, cards, badges, colour meanings (display only)
│   ├── ui.py                   # shared Streamlit helpers (page setup, downloads, messages)
│   └── package_check.py        # friendly message if a package is missing
├── ml/                         # artificial intelligence
│   ├── preprocessing.py        # FR-03 daily series, zero-fill rule, gap check
│   ├── features.py             # FR-04 calendar + lag features (ONE function for training and prediction)
│   ├── models.py               # FR-05 chronological split, 30-day block test, MAE/RMSE
│   └── forecasting.py          # FR-06 full pipeline, model choice, 30-day forecast, saving
├── pages/                      # one file per screen
│   ├── 0_Dashboard.py
│   ├── 1_Medicine_Management.py
│   ├── 2_Sales_Management.py
│   ├── 3_Batch_Inventory.py
│   ├── 4_Demand_Forecasting.py
│   ├── 5_Expiry_Alerts.py
│   ├── 6_Reorder_Suggestions.py
│   └── 7_Data_and_Export.py
├── data/
│   ├── generate_sample_data.py # creates the fictional CSV files (reproducible)
│   ├── holidays.csv            # editable SAMPLE holiday calendar
│   ├── sample_medicines.csv    # fictional
│   ├── sample_sales.csv        # fictional, 2 years ending yesterday
│   ├── sample_batches.csv      # fictional, expiry dates relative to today
│   └── sample_invalid_sales.csv# demo file that shows CSV rejection reasons
├── tests/                      # 93 automated tests (pytest)
└── docs/
    ├── TEST_REPORT.md
    ├── SRS_COMPLETION_REPORT.md
    └── VIVA_PREPARATION.md
```

**Who owns what** (from the proposal): Mahi: `database/`, `ml/`, `data/`, `modules/sample_data.py`, the
usable-stock algorithm in `modules/expiry.py`, ML tests. Jubair: `app.py`, `pages/`, `modules/medicine.py`,
`sales.py`, `inventory.py`, `reorder.py`, `charts.py`, `ui.py`, inventory/reorder tests. Both: integration,
testing, documentation, presentation. Both must be able to explain every part.

## 5. Installation on Windows 11 (VS Code)

Run every command in the **VS Code terminal** (Terminal → New Terminal, `Ctrl+``), which must be
**PowerShell** with its path ending in `MediStock_AI`.

**Step 1: install Python 3.12 and VS Code (once).** In Windows PowerShell:
```
winget install -e --id Python.Python.3.12
winget install -e --id Microsoft.VisualStudioCode
```
Close and reopen PowerShell, then check `py -3.12 --version` → `Python 3.12.x`.
In VS Code install the **Python** extension (Microsoft).

**Step 2: open the project.** Extract the zip to `Documents`, so that `Documents\MediStock_AI\app.py` exists. Then:
```
cd $HOME\Documents\MediStock_AI
code .
```

**Step 3: create and activate a virtual environment.**
```
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```
If you see *"running scripts is disabled"*, run this once, answer `Y`, and activate again:
```
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```
The prompt now starts with `(.venv)`. In VS Code press `Ctrl+Shift+P` → **Python: Select Interpreter** → choose `.venv`.

**Step 4: install the packages and check.**
```
python -m pip install --upgrade pip
pip install -r requirements.txt
python check_setup.py
```
The last line must say `RESULT: setup is complete`.

## 6. Run the application

```
streamlit run app.py
```
The browser opens `http://localhost:8501`. The database file `medistock.db` is created automatically on
first start. Stop the app with `Ctrl+C` in the terminal. Each time you reopen VS Code, activate `.venv` again first.

**Demonstration workflow (about 5 minutes):**
1. Dashboard → **Load fictional sample data** (9 medicines, 2 years of daily sales ending yesterday, 15 batches).
2. Dashboard → **Train / refresh AI forecasts for all medicines** (about 30 seconds). MED009 is refused on
   purpose: it has only 40 days of history.
3. Dashboard: show the alert cards. Expected with the sample data: 1 low-stock alert (MED003), reorder alerts,
   2 expired batches, 4 near-expiry batches (30-day window), and MED009 "not calculated".
4. Demand Forecasting → choose a medicine → **Train models and forecast this medicine**. Show the forecast,
   the Model evaluation tab (4-model comparison, actual vs predicted, feature importance) and the holiday calendar.
5. Expiry Alerts → MED002: the 600-unit batch expiring in 20 days leaves units **at risk**.
6. Reorder Suggestions → choose MED003 → walk through the reorder point and suggested-quantity calculation.
7. Sales Management → record a sale of MED003 and show which batches FEFO used. Delete it and show the
   stock coming back.
8. Sales Management → Import CSV → upload `data/sample_invalid_sales.csv`: 2 valid rows, 9 rejected, each with
   a reason. (Importing the 2 valid rows creates a long gap before the sample history; the Demand Forecasting
   page then shows a gap warning. Delete those two rows afterwards if you continue the demo.)
9. Data and Export → download the CSV reports.

**Optional commands**
```
python data/generate_sample_data.py      # only writes the fictional CSV files (the button above does this too)
python -m pytest                         # runs all automated tests (about 30-60 seconds)
```
The tests use temporary databases, so they never change `medistock.db`.

## 7. Database

Seven SQLite tables (see `database/schema.sql`). Foreign keys are switched on, so a sale or batch can never
point to a medicine that does not exist. All SQL uses `?` placeholders.

| Table | Key columns | Purpose |
|---|---|---|
| `medicines` | **medicine_id** (PK), medicine_name (unique), category, supplier_lead_time_days, safety_stock_units, unit_price, notes | one row per medicine |
| `sales` | **sales_id** (PK), sale_date, medicine_id (FK), quantity_sold ≥ 0, source = manual / csv_import / sample | sales history |
| `batches` | **batch_id** (PK), medicine_id (FK), batch_number (unique per medicine), quantity_available ≥ 0, stock_entry_date, expiry_date | stock by batch |
| `sale_allocations` | **allocation_id** (PK), sales_id (FK), batch_id (FK), quantity > 0 | which batch gave units to a manual sale (for FEFO and restoring) |
| `holidays` | **holiday_date** (PK), holiday_name | editable holiday calendar |
| `forecast_runs` | **run_id** (PK), medicine_id (FK), chosen_model, MAE/RMSE of 4 variants, split info, top features | latest AI result per medicine |
| `forecast_values` | run_id (FK) + forecast_date (PK), predicted_quantity | the 30 forecast days |

No customer or patient information is stored.

## 8. Dataset (fictional)

`data/generate_sample_data.py` (logic in `modules/sample_data.py`) creates **fictional** data with a fixed random
seed (42), so the same end date always gives the same file. It is **not real pharmacy data**.

**Sales CSV columns** (also the import format, one row per medicine per day):

| Column | Meaning | Rule |
|---|---|---|
| `sale_date` | the day | `YYYY-MM-DD`, not in the future |
| `medicine_id` | which medicine | must exist in the medicine list |
| `quantity_sold` | units sold that day (daily total) | whole number ≥ 0 |

How a fictional daily value is made:
`expected = base demand × weekday factor × season factor × holiday factor (0.7) × slow trend (+10% over 2 years)`,
then `quantity = Poisson(expected)`. Friday and Saturday are lower (weekend in Bangladesh). Seasonal factors
differ per medicine (e.g. ORS higher in summer/monsoon, cough syrup higher in winter). MED009 has only 40 days of
history to demonstrate "insufficient data". The 15 sample batches have expiry dates relative to today, so the
demo always shows expired, near-expiry and at-risk stock.

**Holidays:** `data/holidays.csv` holds **sample, configurable** Bangladesh dates for 2024–2027. Lunar
holidays (Eid, Durga Puja) are **approximate**. It is not an official calendar. Edit it on the Demand
Forecasting page → Holiday calendar.

## 9. Machine learning

- **Preprocessing (ml/preprocessing.py):** rows on the same day are added together. Days between the first and
  last record with no row count as 0 units (rule shown on screen). The longest gap is reported, and a warning
  appears if it is over 30 days. Invalid rows never reach this step (rejected at import).
- **Features (ml/features.py):** `lag_1`, `lag_7`, `rolling_mean_7` (only past days), plus calendar features:
  month, weekday (one-hot), `is_weekend` (Fri/Sat), `is_holiday`, season (one-hot). Seasons: Winter Dec–Feb,
  Summer Mar–May, Monsoon Jun–Sep, Autumn Oct–Nov (simplified assumption). One function,
  `build_feature_row()`, builds features for training, testing and future dates, so they are always consistent.
- **Models (ml/models.py):** `LinearRegression()` (baseline) and
  `RandomForestRegressor(n_estimators=100, min_samples_leaf=3, random_state=42)`.
- **Chronological evaluation:** first 80% of days = training, last 20% = test, no shuffling. The test is done in
  30-day blocks. At the start of each block the model may use real sales known up to that day, then must
  forecast day by day using its own predictions. **MAE and RMSE come only from the test days.** Four variants
  are compared: each model with and without calendar features.
- **Choice and forecast (ml/forecasting.py):** the variant with the **lowest test MAE** is chosen (Random Forest
  is not assumed to be better). It is retrained on all history and forecasts 30 days day by day. The 7-day forecast
  is the first 7 of those days. Forecast day 1 = the day after the last recorded sale. Negative predictions become 0.
- **Minimum data:** 67 days of history (7 for lags + 60 usable rows). Less → a readable "not enough history" message.
- **Feature importance:** from the Random Forest with calendar features. One-hot columns are added up (e.g.
  "month"). It shows reliance, **not causation**.

## 10. Inventory calculations and assumptions

**Expired rule:** a batch is expired **on and after** its expiry date and is never sold or counted as usable.
Near expiry = 1 to N days left, N = 7, 15 or 30 (user's choice).

**FEFO (First Expiry, First Out):** a manual sale takes units from the non-expired batch that expires first.
Example: A (30 units, expires first) + B (50 units); a sale of 40 takes 30 from A and 10 from B. The batches used
are stored in `sale_allocations`. Deleting or correcting the sale returns exactly those units. Everything happens
in one transaction. A sale larger than the usable stock is refused and nothing is saved. **Imported CSV sales are
history only and never change stock.**

**Expiry-aware usable stock** (modules/expiry.py). Batches are sorted by expiry (FEFO), `served` starts at 0:
```
demand_before_expiry = forecast demand from today to the day before expiry
demand_left          = max(0, demand_before_expiry - served)
sellable             = min(batch quantity, demand_left)   (rounded down)
at_risk              = batch quantity - sellable
served               = served + sellable
usable stock         = total sellable   (expired units are excluded completely)
```
*Example (forecast 10/day):* A = 100 units, expires in 5 days → demand 50 → sellable 50, **at risk 50**.
B = 200 units, expires in 30 days → demand 300 − 50 served = 250 → sellable 200. **Usable 250, at risk 50.**
Subtracting `served` prevents the same demand from being counted twice.
Assumptions: today counts as a full selling day. Days 1–30 use the daily forecast, and later days use the
30-day average as a flat rate. Deliveries, returns and damage are ignored. This is an **estimate**. No forecast →
no number, and a warning is shown instead.

**Average daily demand (BR-01):** default = the last 30 days of history, counting zero days. The user can choose
60 or 90 days, or the average of the 30-day forecast. The exact period is always shown.
*Example:* 300 units in 30 days → 10 units/day.

**Reorder point (BR-02), WHEN to order:** `(average daily demand × lead time) + safety stock`.
*Example:* (10 × 5) + 20 = **70 units**.

**Two alerts (BR-03), both on expiry-aware usable stock:** reorder alert if usable ≤ reorder point;
low-stock alert if usable ≤ safety stock.

**Suggested order quantity (BR-07), HOW MUCH:**
`max(0, forecast demand over (lead time + order cycle) + safety stock − usable stock)`, rounded up. The order
cycle defaults to 30 days and is adjustable.
*Example:* 10/day, lead time 5, cycle 30 → 35 days → 350; 350 + 20 − 250 = **120 units**.
The app **never places an order**. Every suggestion is for the pharmacy user to review.

## 11. Testing

`python -m pytest` runs 93 automated tests (database, medicine, sales/CSV, inventory/FEFO, expiry, reorder,
preprocessing, features, models, sample data, and every Streamlit page). Full results and the honest list of
what was **not** tested are in `docs/TEST_REPORT.md`.

## 12. Visual design

The interface uses one consistent design across all eight screens. `.streamlit/config.toml` sets the base theme,
and `modules/theme.py` adds the header banner, summary cards, badges and coloured table cells. Design files
only change how data is **shown**. The database, machine-learning and inventory code is unchanged.

| Colour | Meaning |
|---|---|
| Navy `#16324F` | brand: header, sidebar, main buttons, real/historical data in charts |
| Teal `#14B8A6` | AI and information: forecasts, model results, info boxes |
| Green | healthy stock / OK / units expected to sell in time |
| Amber | warning: low stock, reorder needed, near expiry, stock at risk (hatched in charts) |
| Red | critical: expired stock, rejected CSV rows, errors |

Card colours follow the data. For example, the *Expired batches* card is red only when expired batches exist,
and green when there are none. Charts use a legend and the pages show the same numbers in tables, so no
information depends on colour alone. Linear Regression (teal, solid line) and Random Forest (blue, dashed line)
were checked to stay distinguishable for colour-blind readers.

## 13. Login

No login. The SRS (2.3) allows a single local user for this academic version.

## 14. Limitations and future improvements

- Demonstrated on **fictional** data. Accuracy on real pharmacy data is unknown until tested with real data.
- Calendar features look helpful on the sample data, but the generator itself contains weekday/season/holiday
  patterns. Real data may behave differently.
- The 30-day forecast is recursive, so errors can grow over the 30 days.
- After day 30, a flat average rate is assumed for expiry calculations.
- The holiday calendar is a sample with approximate lunar dates.
- One local user, one branch. No online ordering, supplier integration or notifications.
- Future work (SRS 10.2): authentication and roles, multi-branch support, supplier integration, automated
  purchase orders, more advanced forecasting models, notifications, hosted deployment.

## 15. Common problems

| Problem | Fix |
|---|---|
| `streamlit` is not recognized | Activate the environment: `.\.venv\Scripts\Activate.ps1` |
| Red box "Missing Python package(s)" | `pip install -r requirements.txt` inside the activated environment |
| Port 8501 already in use | `streamlit run app.py --server.port 8502` |
| Want a clean start | Data and Export → Empty the database, or close the app and delete `medistock.db` |
| History-is-old warning | Load the sample data again (it always ends yesterday) or add recent sales, then retrain |
