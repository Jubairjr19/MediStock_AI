# MediStock AI — Viva Preparation Notes

Simple explanations for **Iqtidar Rashid Mahi** and **Jubair Hussain**. Both of you should be able to explain every
section, not only your own files.

---

## 1. The project in 30 seconds

Pharmacies run out of some medicines and throw away others that expire. MediStock AI learns from past daily sales
and forecasts the next 7 and 30 days. It then checks each stock batch and asks whether it will be sold before it
expires. It counts only the stock that will really sell (**expiry-aware usable stock**) and uses it to decide
**when** to reorder (reorder point) and **how much** (suggested quantity). A person always makes the final decision.

## 2. Complete workflow

```
Medicine records ─┬─> Sales history (manual / CSV) ──> Preprocessing ──> Features ──> LR + RF ──> Test (MAE, RMSE)
                  │                                                                        │
                  │                                         choose lowest MAE, retrain, forecast 30 days
                  │                                                                        │
                  └─> Batches (qty, expiry) ──> Expiry status ──> Expiry-aware usable stock <┘
                                                                   │
                                              Reorder point + alerts + suggested quantity
                                                                   │
                                                      Dashboard ── CSV export
```

1. `streamlit run app.py` starts the app. `app.py` builds the menu, and every page creates the tables if needed.
2. The user adds medicines (lead time, safety stock), sales and batches, or loads the fictional sample data.
3. Forecasting: clean the daily series → make features → train and test 4 model variants → choose the lowest
   MAE → retrain on all history → forecast 30 days → save to SQLite.
4. Expiry: classify batches (expired / near expiry / OK) → simulate FEFO with the forecast → usable and at-risk stock.
5. Reorder: average daily demand → reorder point → compare with usable stock → alerts → suggested quantity.
6. Dashboard and exports read the saved results.

## 3. Every major module

| File | What it does | Connects to |
|---|---|---|
| `database/schema.sql`, `db.py` | 7 tables; open connection with foreign keys ON; read/write helpers | used by every module |
| `modules/common.py` | one date format (YYYY-MM-DD), whole-number checks, "today" | all modules |
| `modules/medicine.py` | add/edit/search/delete medicines; blocks delete with dependent records | sales, batches, reorder |
| `modules/sales.py` | manual sale with FEFO, restore on delete/correct, CSV validation and import | inventory (FEFO), preprocessing |
| `modules/inventory.py` | batches, expired rule, `plan_fefo_allocation`, `allocate_stock_fefo` | sales, expiry |
| `ml/preprocessing.py` | sales rows → one value per day, zero-fill, gap check | features, reorder |
| `ml/features.py` | `build_feature_row` = lag + calendar features (one function everywhere) | models, forecasting |
| `ml/models.py` | chronological split, 30-day block test, MAE/RMSE, day-by-day prediction | forecasting |
| `ml/forecasting.py` | full pipeline, model choice, save/read forecasts, demand helper | expiry, reorder, pages |
| `modules/expiry.py` | expiry status, expiry-aware usable stock | reorder, pages |
| `modules/reorder.py` | average demand, reorder point, alerts, suggested quantity | dashboard, reorder page |
| `modules/sample_data.py` | reproducible fictional data + loader | data page, dashboard |
| `modules/charts.py`, `ui.py` | charts and shared page helpers | pages |
| `pages/*.py`, `app.py` | screens only: collect input, show results | call the modules above |

**Why this split?** The calculations (modules, ml) contain no Streamlit code, so they can be tested with pytest and
explained on their own. The pages only show things.

## 4. Libraries and their uses

- **Streamlit** – builds the web interface with Python only (forms, tables, buttons, charts).
- **Pandas** – DataFrames (tables): reading CSV, dates, grouping sales per day, filling missing days.
- **NumPy** – number arrays; Poisson random numbers for the fictional data.
- **Scikit-learn** – `LinearRegression`, `RandomForestRegressor`, `mean_absolute_error`, `mean_squared_error`.
- **Matplotlib** – line and bar charts.
- **sqlite3** (built into Python) – the database file; no server needed.
- **pytest** – automated tests.

## 5. Machine learning explained simply

**Linear Regression** draws the "best straight-line rule" through the data:
`prediction = b0 + b1×lag_1 + b2×lag_7 + b3×rolling_mean_7 + b4×is_weekend + …`. It learns one weight per feature.
It is simple, fast and easy to explain, which makes it a good **baseline**.

**Random Forest** builds 100 decision trees. Each tree learns if-then rules ("if rolling_mean_7 > 45 and weekday is
Friday then …") from a random sample of the data. The forest **averages** the trees' answers. It can learn
non-linear patterns, but it is not automatically better: in our sample results Linear Regression had the lower
MAE for most medicines.

**Training and testing.** Training = the model looks at past days and the real answers and learns its rules.
Testing = we hide some days, let the model predict them, and compare with the real values.

**Why chronological?** Sales are a time series. If we shuffled the days, the model could train on December and be
tested on November, so it would "see the future". That is **data leakage**, and it makes results look better than
they really are. We train on the first 80% of the days and test on the last 20%. In our sample: 578 training days,
then 145 test days.

**Why 30-day blocks and day-by-day prediction?** Our lag features need yesterday's sales. In a real forecast,
day 2's "yesterday" is unknown, so we use our own day-1 prediction. The test does exactly the same thing in 30-day
blocks, so the score matches how the app really forecasts.

**After testing** we retrain the chosen variant on **all** history (including the test days) so the real forecast
also learns from the newest weeks. The score was already measured fairly before this.

**MAE** (Mean Absolute Error) = the average size of the mistakes.
Actual 10, 12, 8; predicted 11, 10, 8 → errors 1, 2, 0 → MAE = 3/3 = **1.0 unit/day**.
**RMSE** (Root Mean Squared Error) = √((1² + 2² + 0²)/3) = √1.67 = **1.29**. It punishes big mistakes more.
Lower is better for both, and RMSE ≥ MAE always.

**Feature importance** (Random Forest) = how much each feature helped the trees make better splits. The values
add up to 1. Month, weekday and season are each the sum of their one-hot columns. It shows what the model
**relied on**, not what **causes** demand.

**Calendar / seasonal features**
- *month* – some medicines sell more in certain months.
- *weekday* + *is_weekend* (Friday/Saturday in Bangladesh) – weekly rhythm.
- *is_holiday* – from the editable holiday calendar; shops may sell less.
- *season* – Winter (Dec–Feb), Summer (Mar–May), Monsoon (Jun–Sep), Autumn (Oct–Nov): e.g. ORS in hot months,
  cough syrup in winter.

They are made by the **same function** for training and future dates. We compare models **with and without**
them and only claim an improvement when the test MAE is lower.

**One-hot encoding**: month becomes 12 yes/no columns instead of the numbers 1–12, so Linear Regression does not
think December is "12 times January".

## 6. Inventory explained simply

**Batch-wise inventory:** stock is stored per batch (batch number, quantity, expiry date), because units from
different deliveries expire on different days. Total stock = the sum of the batches.

**FEFO (First Expiry, First Out):** sell the batch that expires first.
A = 30 units (expires 10 Jan), B = 50 units (expires 1 Mar). A sale of 40 → 30 from A + 10 from B.
Expired batches are never used. The batches used are saved in `sale_allocations`, so deleting the sale puts
exactly those units back.

**Expired rule:** expired **on and after** the expiry date (conservative).

**Expiry-aware usable stock:** forecast 10/day. A: 100 units expiring in 5 days → only 50 will sell → **50 at risk**.
B: 200 units expiring in 30 days → 300 demand − 50 already used = 250 → all 200 sell.
**Usable = 250, not 300.** We subtract the demand already "served" so the same customers are not counted twice.

**Average daily demand:** last 30 days of history (zero days included) by default. Example: 300 units / 30 days = 10.

**Safety stock:** extra units kept in case demand is higher or the supplier is late. It is set per medicine.

**Reorder point (WHEN):** `(average daily demand × lead time) + safety stock`. (10 × 5) + 20 = **70**.
While we wait 5 days we sell about 50, plus 20 spare.

**Suggested quantity (HOW MUCH):** `forecast demand over (lead time + order cycle) + safety stock − usable stock`.
10/day × 35 days = 350; 350 + 20 − 250 = **120 units**, for human review.

**Alerts:** reorder alert = usable ≤ reorder point. Low-stock alert = usable ≤ safety stock (more serious).

## 7. Real results from the fictional sample data

The numbers below were produced on 2026-12-05 (history 2024-12-05 to 2026-12-04; test period from 2026-07-13).
They change if you load the data on another day, because the history always ends yesterday.

| Medicine | LR MAE | RF MAE | Best without calendar | Chosen |
|---|---|---|---|---|
| MED001 Paracetamol | 6.49 | 6.29 | 7.58 | Random Forest (with calendar) |
| MED002 ORS | 4.04 | 4.22 | 4.74 | Linear Regression (with calendar) |
| MED004 Omeprazole | 4.22 | 4.31 | 4.66 | Linear Regression (with calendar) |
| MED008 Cough syrup | 2.56 | 2.62 | 2.93 | Linear Regression (with calendar) |

Honest interpretation: calendar features lowered the error for every sample medicine, **but the fictional data was
generated with weekday, season and holiday effects**, so this does not prove they will help on real pharmacy data.

---

## 8. Likely viva questions (with short answers)

**Project and design**
1. *What problem does MediStock AI solve?* – Shortages and expired-stock waste: it forecasts demand and counts only
   stock that will sell before expiry when deciding to reorder.
2. *Who are the users?* – Pharmacy owners and inventory staff (one local user).
3. *Does it give medical advice?* – No. It only plans inventory. No diagnosis, dosage or treatment.
4. *Why Python?* – Required by the course. It has the best ML and data libraries, and it is readable for beginners.
5. *Why Streamlit?* – It builds a web interface in pure Python, with no HTML/JavaScript needed.
6. *Why SQLite?* – A single local file, built into Python, no server, enough for one pharmacy, supports foreign keys.
7. *How many tables, and why `sale_allocations`?* – Seven. `sale_allocations` remembers which batch gave units to a
   sale, so FEFO is traceable and deleting a sale restores the right batches.
8. *What is a foreign key?* – A column that must match a key in another table, e.g. every sale's `medicine_id`
   must exist in `medicines`.
9. *Why can't you delete a medicine that has sales?* – The sales history and batches would point to nothing, and
   the AI would lose data. Deletion is blocked and the number of dependent records is shown.
10. *What is a parameterized query?* – SQL with `?` placeholders. Values are passed separately, which prevents
    SQL injection and quoting errors.
11. *What is a transaction and where do you use one?* – A group of changes saved all together or not at all. A
    sale plus its batch updates is one transaction, so inventory is never half-updated.

**Data**
12. *Is the dataset real?* – No. It is fictional, generated with a fixed seed, and clearly labelled in the app and
    the files.
13. *How was it generated?* – Base demand × weekday × season × holiday × trend, then Poisson random noise.
14. *Why does it end yesterday?* – So forecasts start today and match the expiry dates, which are also relative
    to today.
15. *What does preprocessing do?* – Adds same-day rows together, fills days with no record as 0 (documented),
    reports the longest gap, and sorts by date.
16. *How does the CSV import handle bad rows?* – Each row is checked (missing value, date format, future date,
    unknown medicine, negative or decimal quantity, duplicate in the file or the database). Bad rows are listed
    with the reason and not imported.
17. *Why reject duplicate medicine-date rows?* – The CSV holds daily totals, so a second row for the same day is
    ambiguous. It also stops the same file being imported twice.
18. *Do imported sales reduce stock?* – No. They are history only. Only manual sales deduct stock (FEFO).

**Machine learning**
19. *Which algorithms and why two?* – Linear Regression as a simple baseline, and Random Forest for non-linear
    patterns. Comparing them shows whether the complex model is worth it.
20. *Explain Linear Regression.* – It learns one weight per feature. The prediction is the weighted sum plus
    an intercept.
21. *Explain Random Forest.* – Many decision trees trained on random samples. The prediction is their average.
22. *Is Random Forest always better?* – No. On our sample data Linear Regression had the lower test MAE for most
    medicines. We choose by the actual test MAE.
23. *What are your features?* – lag_1, lag_7, rolling_mean_7, month, weekday, is_weekend, is_holiday, season.
24. *What is a lag feature?* – A past value used as input, e.g. lag_7 = sales on the same weekday last week.
25. *How do you avoid data leakage?* – Chronological split, lags use only earlier days, the model trains only on
    the training period, and metrics come only from test days.
26. *Why is the split 80/20 by date, not random?* – So the model never learns from the future it is tested on.
27. *What is recursive (day-by-day) forecasting?* – Each predicted day is fed back as "yesterday" for the next
    day, because future sales are unknown.
28. *Why test in 30-day blocks?* – The app forecasts 30 days ahead, so the test measures the same task.
29. *What are MAE and RMSE?* – Average absolute error, and the root of the average squared error (penalises big
    errors). Both are in units per day, and lower is better.
30. *Why report test error, not training error?* – Training error is optimistic because the model has already
    seen those answers. The SRS (BR-06) requires held-out data.
31. *What is feature importance?* – How much the Random Forest relied on each feature. It is not proof of cause.
32. *Did calendar features help?* – On the sample data, yes (lower MAE for every medicine), but the fictional
    data contains those patterns by design. On real data it must be re-tested.
33. *How is the final model chosen?* – The lowest test MAE among 4 variants (LR/RF × with/without calendar). It
    is then retrained on all history.
34. *What if there is too little data?* – At least 67 days are required. Otherwise a readable message appears and
    no forecast is invented (MED009 demonstrates this).
35. *Why can a forecast be negative and what do you do?* – Linear Regression can go below zero. We set it to 0
    because you cannot sell negative units.
36. *Why one-hot encode month and weekday?* – So the model treats them as categories, not as sizes.
37. *Is the 7-day forecast a separate model?* – No. It is the first 7 days of the 30-day forecast.

**Inventory**
38. *What is FEFO?* – First Expiry, First Out: sell the earliest-expiring non-expired batch first.
39. *When is a batch expired?* – On and after its expiry date. Expired stock is never usable.
40. *What is expiry-aware usable stock?* – Stock expected to be sold before it expires, estimated with the
    forecast and FEFO. Expired and at-risk units are excluded.
41. *How do you avoid counting the same demand twice?* – We subtract the demand already served by earlier batches
    (the `served` variable).
42. *What happens after the 30-day forecast ends?* – The average forecast per day is used as a flat rate
    (a documented assumption).
43. *Formula for the reorder point?* – (average daily demand × lead time) + safety stock, e.g. (10 × 5) + 20 = 70.
44. *What is safety stock?* – Extra buffer for unexpected demand or late delivery.
45. *Reorder point vs reorder quantity?* – The point says WHEN (a trigger level). The quantity says HOW MUCH
    (demand over lead time + order cycle + safety stock − usable stock).
46. *What is the difference between the low-stock and reorder alerts?* – Reorder: usable ≤ reorder point. Low
    stock: usable ≤ safety stock (more urgent).
47. *Does the app place orders?* – Never. All suggestions are for human review.
48. *Which period is used for average daily demand?* – The last 30 days of history by default (60/90 days or the
    forecast average can be chosen), and it is shown on screen.

**Testing and limitations**
49. *How did you test it?* – 93 automated pytest tests (calculations, database rules, CSV, ML, every page with
    Streamlit's AppTest), plus a manual browser check. See TEST_REPORT.md.
49b. *Why these colours?* – Each colour has one meaning: green = healthy, amber = warning (low stock, near
    expiry, at risk), red = expired/critical, teal = AI results, navy = brand and real data. The cards change colour
    from the actual numbers, e.g. the expired-batches card turns red only when expired stock exists.
50. *Main limitations?* – Fictional data, recursive error growth, the flat rate after 30 days, an approximate
    holiday calendar, a single user and branch.
51. *Future improvements?* – Real data, user roles, multi-branch support, supplier integration, more models,
    notifications, deployment.

## 9. Two-minute demo script

1. Dashboard → load sample data → train all (explain MED009 being refused).
2. Show the cards: low stock (MED003), reorder alerts, expired, near expiry, at risk.
3. Demand Forecasting (MED002) → forecast, model evaluation table, actual vs predicted, feature importance.
4. Expiry Alerts (MED002) → the batch-level table shows 392 units at risk (numbers depend on the day).
5. Reorder (MED003) → read the reorder point and suggested quantity calculation aloud.
6. Sales → sell 35 units of MED003 → FEFO uses CTZ-C01 first → delete the sale → stock restored.
7. Import `data/sample_invalid_sales.csv` → show the rejection reasons.
