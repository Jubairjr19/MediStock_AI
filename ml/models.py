"""
ml/models.py - trains and fairly tests Linear Regression and Random Forest.

HOW THE TEST WORKS (chronological, no data leakage)
---------------------------------------------------
1. The daily rows are kept in date order. Nothing is shuffled.
2. The first 80% of rows are the TRAINING period, the last 20% the TEST period.
3. Both models learn ONLY from the training rows.
4. The test period is cut into blocks of 30 days. For each block we pretend
   "today" is the first day of that block:
       - the model may use real sales from BEFORE the block (they are known then)
       - inside the block it must forecast day by day, feeding its own
         predictions back in as lag values (exactly like a real 30-day forecast)
5. MAE and RMSE compare these predictions with the real test sales.
So the score measures the same kind of 30-day forecast the app really makes,
and the models never see the answers they are tested on.

Example of the metrics:
    actual    = [10, 12, 8]
    predicted = [11, 10, 8]
    errors    = [ 1,  2, 0]
    MAE  = (1 + 2 + 0) / 3                = 1.00 unit per day
    RMSE = sqrt((1 + 4 + 0) / 3) = sqrt(1.67) = 1.29 units per day
RMSE punishes big mistakes more than MAE because errors are squared first.
"""

import math

import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error

from ml.features import build_feature_row, get_feature_columns, make_training_table

MIN_TRAINING_ROWS = 60   # fewer usable days than this -> "insufficient data"
TEST_FRACTION = 0.20     # last 20% of the days are used for testing
MIN_TEST_ROWS = 7
BLOCK_DAYS = 30          # the test is done in 30-day forecast blocks
MODEL_NAMES = ["Linear Regression", "Random Forest"]


def create_model(model_name):
    """Make a new, untrained model."""
    if model_name == "Linear Regression":
        return LinearRegression()
    # random_state=42 makes the Random Forest give the same result every run.
    return RandomForestRegressor(n_estimators=100, min_samples_leaf=3, random_state=42, n_jobs=1)


def calculate_metrics(actual, predicted):
    """Return (MAE, RMSE) for two lists of numbers."""
    mae = mean_absolute_error(actual, predicted)
    rmse = math.sqrt(mean_squared_error(actual, predicted))
    return mae, rmse


def predict_day_by_day(model, past_values, forecast_dates, holiday_set, use_calendar):
    """Forecast several days, one day at a time (recursive forecasting).

    For day 1 the lag features come from real sales.
    For day 2 onwards, the prediction for the previous day is used as its lag value,
    because the real sales of those future days are not known yet.
    Negative predictions are changed to 0 (you cannot sell -3 units).
    """
    values = list(past_values)  # copy, so the real history is not changed
    columns = get_feature_columns(use_calendar)
    predictions = []
    for forecast_date in forecast_dates:
        row = build_feature_row(forecast_date, values, holiday_set, use_calendar)
        features = pd.DataFrame([row], columns=columns)
        predicted = float(model.predict(features)[0])
        predicted = max(0.0, predicted)
        predictions.append(predicted)
        values.append(predicted)
    return predictions


def count_test_rows(number_of_rows):
    """How many of the newest rows are kept for testing."""
    return max(MIN_TEST_ROWS, int(round(number_of_rows * TEST_FRACTION)))


def evaluate_models(dates, values, holiday_set, use_calendar):
    """Train both models on the training period and test them on the test period.

    dates, values : the complete daily series (lists, oldest first, no gaps)
    Returns a dictionary with metrics, test predictions and the trained models.
    Raises ValueError with a readable message if there is not enough data.
    """
    X, y, row_dates = make_training_table(dates, values, holiday_set, use_calendar)
    if len(X) < MIN_TRAINING_ROWS:
        raise ValueError(
            f"Not enough history: {len(values)} days available, but at least "
            f"{MIN_TRAINING_ROWS + 7} days are needed (7 for lag features + "
            f"{MIN_TRAINING_ROWS} usable rows). A forecast would be unreliable."
        )

    test_rows = count_test_rows(len(X))
    train_rows = len(X) - test_rows
    X_train = X.iloc[:train_rows]
    y_train = y[:train_rows]

    # Position of the first test day inside the full daily series.
    # Training rows start at day 7, so row number train_rows is day 7 + train_rows.
    first_test_position = 7 + train_rows
    test_dates = dates[first_test_position:]
    actual = values[first_test_position:]

    trained_models = {}
    test_predictions = {}
    metrics = {}
    for model_name in MODEL_NAMES:
        model = create_model(model_name)
        model.fit(X_train, y_train)
        trained_models[model_name] = model

        predictions = []
        block_start = first_test_position
        while block_start < len(values):
            block_end = min(block_start + BLOCK_DAYS, len(values))
            history_before_block = values[:block_start]  # real sales known at that time
            block_dates = dates[block_start:block_end]
            predictions.extend(
                predict_day_by_day(model, history_before_block, block_dates, holiday_set, use_calendar)
            )
            block_start = block_end

        test_predictions[model_name] = predictions
        metrics[model_name] = calculate_metrics(actual, predictions)

    test_table = pd.DataFrame({"date": test_dates, "actual": actual})
    for model_name in MODEL_NAMES:
        test_table[model_name] = test_predictions[model_name]

    return {
        "metrics": metrics,
        "test_table": test_table,
        "models": trained_models,
        "train_rows": train_rows,
        "test_rows": test_rows,
        "train_end": row_dates[train_rows - 1],
        "test_start": test_dates[0],
        "feature_columns": get_feature_columns(use_calendar),
    }


def train_on_all_history(model_name, dates, values, holiday_set, use_calendar):
    """After testing, train a fresh model on ALL history for the real future forecast.

    The test score was already measured honestly on unseen data. Using all
    history for the final forecast lets the model learn the most recent weeks too.
    """
    X, y, _ = make_training_table(dates, values, holiday_set, use_calendar)
    model = create_model(model_name)
    model.fit(X, y)
    return model
