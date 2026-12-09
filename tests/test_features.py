"""Calendar and lag features, prepared identically for training and prediction (SRS FR-04, FR-06, AC-06)."""

from datetime import date, timedelta

from ml import features


def test_seasons():
    assert features.get_season(1) == "Winter"
    assert features.get_season(12) == "Winter"
    assert features.get_season(4) == "Summer"
    assert features.get_season(7) == "Monsoon"
    assert features.get_season(10) == "Autumn"


def test_calendar_features_for_a_friday_holiday():
    friday = date(2026, 3, 20)  # a Friday
    row = features.build_feature_row(friday, [1, 2, 3, 4, 5, 6, 7], {"2026-03-20"}, use_calendar=True)
    assert row["is_weekend"] == 1          # Friday is weekend in Bangladesh
    assert row["is_holiday"] == 1
    assert row["month_3"] == 1 and row["month_4"] == 0
    assert row["weekday_4"] == 1
    assert row["season_Summer"] == 1 and row["season_Winter"] == 0


def test_lag_features_only_use_past_days():
    row = features.build_feature_row(date(2026, 1, 8), [1, 2, 3, 4, 5, 6, 7], set(), use_calendar=False)
    assert row == {"lag_1": 7, "lag_7": 1, "rolling_mean_7": 4.0}


def test_without_calendar_has_only_lag_columns():
    assert features.get_feature_columns(False) == ["lag_1", "lag_7", "rolling_mean_7"]
    assert len(features.get_feature_columns(True)) == 3 + 12 + 7 + 2 + 4


def test_training_rows_equal_prediction_rows():
    """The row built for training a date is exactly the row built when predicting that date."""
    start = date(2026, 1, 1)
    dates = [start + timedelta(days=i) for i in range(20)]
    values = [float(i % 5) for i in range(20)]
    holidays = {"2026-01-15"}
    X, y, row_dates = features.make_training_table(dates, values, holidays, use_calendar=True)
    position = row_dates.index(date(2026, 1, 15))
    prediction_row = features.build_feature_row(date(2026, 1, 15), values[:14], holidays, use_calendar=True)
    assert list(X.iloc[position]) == [prediction_row[column] for column in X.columns]
    assert y[position] == values[14]
    assert len(X) == 13  # first 7 days have no full week of history


def test_grouped_importance_adds_one_hot_columns():
    table = features.group_feature_importance(["lag_1", "month_1", "month_2", "season_Winter"], [0.5, 0.1, 0.2, 0.2])
    grouped = dict(zip(table["feature"], table["importance"]))
    assert abs(grouped["month"] - 0.3) < 1e-9
    assert grouped["lag_1"] == 0.5 and grouped["season"] == 0.2
