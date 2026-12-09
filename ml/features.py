"""
ml/features.py - turns a date + past sales into the numbers (features) the AI models use.

THE MOST IMPORTANT RULE IN THIS FILE
------------------------------------
There is ONE function, build_feature_row(), that makes the features for a day.
It is used for:
    * training rows      (past days, using real past sales)
    * test predictions   (using real sales before the test block, then predictions)
    * future forecasts   (using real sales, then the model's own predictions)
Because the same function is always used, training and prediction can never
disagree about how a feature is calculated (SRS FR-06, AC-06).

Features for a target day D (all of them only look at days BEFORE D):
    lag_1           = sales on the day before D
    lag_7           = sales 7 days before D (same weekday last week)
    rolling_mean_7  = average sales of the 7 days before D
Calendar features (can be switched off to compare "with" vs "without"):
    month_1 ... month_12      1 for D's month, 0 for the others (one-hot)
    weekday_0 ... weekday_6   1 for D's weekday (0 = Monday), 0 for the others
    is_weekend                1 if D is Friday or Saturday (weekend in Bangladesh)
    is_holiday                1 if D is in the editable holiday calendar
    season_Winter ... season_Autumn   1 for D's season

Why "one-hot"? If we gave Linear Regression month = 1..12 as one number,
it would think December (12) is "12 times more" than January (1).
One-hot columns treat each month as its own yes/no switch instead.
"""

import pandas as pd

LAG_FEATURES = ["lag_1", "lag_7", "rolling_mean_7"]
SEASONS = ["Winter", "Summer", "Monsoon", "Autumn"]
WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEEKEND_DAYS = [4, 5]  # Friday and Saturday (Python counts Monday as 0)
DAYS_OF_HISTORY_NEEDED = 7  # lag_7 needs 7 earlier days


def get_season(month):
    """Simplified four-season version of Bangladesh's climate (documented assumption).

    Winter = Dec-Feb, Summer = Mar-May, Monsoon = Jun-Sep, Autumn = Oct-Nov.
    """
    if month in (12, 1, 2):
        return "Winter"
    if month in (3, 4, 5):
        return "Summer"
    if month in (6, 7, 8, 9):
        return "Monsoon"
    return "Autumn"


def get_feature_columns(use_calendar):
    """Return the list of feature column names, always in the same order."""
    columns = list(LAG_FEATURES)
    if use_calendar:
        for month in range(1, 13):
            columns.append(f"month_{month}")
        for weekday in range(7):
            columns.append(f"weekday_{weekday}")
        columns.append("is_weekend")
        columns.append("is_holiday")
        for season in SEASONS:
            columns.append(f"season_{season}")
    return columns


def build_feature_row(target_date, past_values, holiday_set, use_calendar):
    """Make the features for ONE day.

    target_date : the day we want to predict (a datetime.date)
    past_values : list of daily quantities for the days just BEFORE target_date,
                  in date order (the last item is the day before target_date)
    holiday_set : set of holiday dates as 'YYYY-MM-DD' text
    use_calendar: True = add calendar features, False = lag features only
    """
    if len(past_values) < DAYS_OF_HISTORY_NEEDED:
        raise ValueError("At least 7 earlier days are needed to build lag features.")

    last_seven_days = past_values[-7:]
    row = {
        "lag_1": past_values[-1],
        "lag_7": past_values[-7],
        "rolling_mean_7": sum(last_seven_days) / 7,
    }

    if use_calendar:
        for month in range(1, 13):
            row[f"month_{month}"] = 1 if target_date.month == month else 0
        for weekday in range(7):
            row[f"weekday_{weekday}"] = 1 if target_date.weekday() == weekday else 0
        row["is_weekend"] = 1 if target_date.weekday() in WEEKEND_DAYS else 0
        row["is_holiday"] = 1 if target_date.strftime("%Y-%m-%d") in holiday_set else 0
        season = get_season(target_date.month)
        for season_name in SEASONS:
            row[f"season_{season_name}"] = 1 if season == season_name else 0

    return row


def make_training_table(dates, values, holiday_set, use_calendar):
    """Build the training table from a daily sales series.

    dates  : list of datetime.date, one per day, no gaps
    values : list of quantities sold on those days
    Returns (X, y, row_dates):
        X         - DataFrame of features
        y         - list of actual quantities (the answers the model learns)
        row_dates - the date of each row
    The first 7 days are skipped because they have no full week of history.
    """
    rows = []
    targets = []
    row_dates = []
    for position in range(DAYS_OF_HISTORY_NEEDED, len(values)):
        past_values = values[:position]  # only days BEFORE this one -> no leakage
        rows.append(build_feature_row(dates[position], past_values, holiday_set, use_calendar))
        targets.append(values[position])
        row_dates.append(dates[position])
    X = pd.DataFrame(rows, columns=get_feature_columns(use_calendar))
    return X, targets, row_dates


def describe_calendar(target_date, holiday_set):
    """Human-readable calendar information for one date (used in tables)."""
    return {
        "month": target_date.month,
        "weekday": WEEKDAY_NAMES[target_date.weekday()],
        "is_weekend": "Yes" if target_date.weekday() in WEEKEND_DAYS else "No",
        "is_holiday": "Yes" if target_date.strftime("%Y-%m-%d") in holiday_set else "No",
        "season": get_season(target_date.month),
    }


def group_feature_importance(columns, importances):
    """Add up one-hot importances so the chart shows 'month' instead of 12 columns.

    Example: month_1 = 0.01, month_2 = 0.02, ... -> month = total of all twelve.
    Returns a DataFrame with columns feature and importance, largest first.
    """
    totals = {}
    for column, importance in zip(columns, importances):
        if column.startswith("month_"):
            group = "month"
        elif column.startswith("weekday_"):
            group = "weekday"
        elif column.startswith("season_"):
            group = "season"
        else:
            group = column
        totals[group] = totals.get(group, 0.0) + float(importance)
    table = pd.DataFrame({"feature": list(totals.keys()), "importance": list(totals.values())})
    table = table.sort_values("importance", ascending=False).reset_index(drop=True)
    return table
