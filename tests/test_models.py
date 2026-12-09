"""Model training, chronological evaluation, MAE/RMSE, forecasts, feature importance
(SRS FR-05, FR-06, BR-06, AC-04, AC-05)."""

import math
from datetime import date, timedelta

import numpy as np
import pytest

from ml import models
from ml.forecasting import get_latest_forecast, run_forecast_for_medicine

START = date(2025, 1, 1)


def make_series(number_of_days, seed=1):
    """A simple series with a weekly pattern and noise (for testing only)."""
    random_generator = np.random.default_rng(seed)
    dates = [START + timedelta(days=i) for i in range(number_of_days)]
    values = [float(20 + 8 * (day.weekday() == 0) - 6 * (day.weekday() == 4) + random_generator.poisson(3))
              for day in dates]
    return dates, values


def test_metrics_match_hand_calculation():
    mae, rmse = models.calculate_metrics([10, 12, 8], [11, 10, 8])
    assert mae == pytest.approx(1.0)
    assert rmse == pytest.approx(math.sqrt(5 / 3))  # 1.29


def test_chronological_split_and_metrics_from_test_data_only():
    dates, values = make_series(200)
    result = models.evaluate_models(dates, values, set(), use_calendar=True)
    rows = 200 - 7
    assert result["test_rows"] == round(rows * 0.2)
    assert result["train_rows"] + result["test_rows"] == rows
    assert result["train_end"] < result["test_start"]           # all training days come before test days
    table = result["test_table"]
    assert len(table) == result["test_rows"]
    assert list(table["actual"]) == values[-result["test_rows"]:]  # test = the newest days
    for name in models.MODEL_NAMES:
        mae, rmse = models.calculate_metrics(table["actual"], table[name])
        assert result["metrics"][name] == pytest.approx((mae, rmse))
        assert rmse >= mae


def test_no_leakage_changing_test_days_does_not_change_trained_model():
    dates, values = make_series(200)
    first = models.evaluate_models(dates, values, set(), use_calendar=False)
    changed = list(values)
    for position in range(len(changed) - first["test_rows"], len(changed)):
        changed[position] = 999.0  # wildly different "future"
    second = models.evaluate_models(dates, changed, set(), use_calendar=False)
    first_lr = first["models"]["Linear Regression"]
    second_lr = second["models"]["Linear Regression"]
    assert np.allclose(first_lr.coef_, second_lr.coef_)
    assert first_lr.intercept_ == pytest.approx(second_lr.intercept_)


def test_insufficient_data_gives_readable_error():
    dates, values = make_series(40)
    with pytest.raises(ValueError, match="Not enough history"):
        models.evaluate_models(dates, values, set(), use_calendar=True)


def test_day_by_day_forecast_is_non_negative_and_full_length():
    dates, values = make_series(120)
    model = models.train_on_all_history("Random Forest", dates, values, set(), True)
    future = [dates[-1] + timedelta(days=i) for i in range(1, 31)]
    predictions = models.predict_day_by_day(model, values, future, set(), True)
    assert len(predictions) == 30
    assert min(predictions) >= 0


def test_full_pipeline_on_sample_medicine(sample_db):
    result = run_forecast_for_medicine("MED004")
    forecast = result["forecast_table"]
    assert len(forecast) == 30
    assert forecast["date"].iloc[0] == result["info"]["end_date"] + timedelta(days=1)
    assert (forecast["predicted_quantity"] >= 0).all()
    # the chosen variant really has the lowest test MAE of the four
    all_maes = [result["with_calendar"]["metrics"][name][0] for name in models.MODEL_NAMES] + \
               [result["without_calendar"]["metrics"][name][0] for name in models.MODEL_NAMES]
    chosen_calendar = result["with_calendar"] if result["uses_calendar"] else result["without_calendar"]
    assert chosen_calendar["metrics"][result["chosen_model_name"]][0] == pytest.approx(min(all_maes))
    # feature importance comes from the trained Random Forest and adds up to 1
    assert result["importance"]["importance"].sum() == pytest.approx(1.0)
    # results are saved and can be read back
    run, saved = get_latest_forecast("MED004")
    assert run["chosen_model"] == result["chosen_model"]
    assert len(saved) == 30


def test_pipeline_refuses_short_history(sample_db):
    with pytest.raises(ValueError, match="Not enough history"):
        run_forecast_for_medicine("MED009")
