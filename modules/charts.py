"""
modules/charts.py - all Matplotlib charts used by the pages.

Each function takes ready-made data and returns a Matplotlib figure.
The page shows it with show_chart(figure). Charts only DRAW data; they never change it.

Colour rules (the same meaning as everywhere in the app, see modules/theme.py):
 * Navy  = real / historical data (actual sales)
 * Teal  = Linear Regression and other AI results;  Blue (dashed) = Random Forest
 * Green = usable stock,  Amber (hatched) = stock at risk,  Red = expired stock
 * thin lines, light grid, one y-axis only, a legend whenever there is more than one series
Every chart has a matching table on its page, so no information depends on colour alone.
"""

import matplotlib

matplotlib.use("Agg")  # draw charts without opening a window (needed inside Streamlit)
import matplotlib.pyplot as plt  # noqa: E402

NAVY = "#16324F"
TEAL = "#0D9488"
TEAL_LIGHT = "#14B8A6"
BLUE = "#2563EB"
MUTED = "#64748B"
TEXT = "#1F2937"
GRID = "#E5EAF0"
STATUS_GOOD = "#16A34A"
STATUS_WARNING = "#F59E0B"
STATUS_CRITICAL = "#DC2626"

plt.rcParams.update({
    "font.size": 9,
    "axes.titleweight": "bold",
    "axes.titlesize": 11,
    "axes.titlecolor": TEXT,
    "axes.labelcolor": MUTED,
    "figure.dpi": 120,
    "hatch.color": "white",
    "hatch.linewidth": 1.2,
})


def _new_figure(width=9, height=3.6):
    figure, axes = plt.subplots(figsize=(width, height))
    figure.patch.set_facecolor("white")
    axes.set_facecolor("white")
    axes.grid(axis="y", color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)
    for side in ["top", "right"]:
        axes.spines[side].set_visible(False)
    for side in ["left", "bottom"]:
        axes.spines[side].set_color(GRID)
    axes.tick_params(colors=MUTED, labelsize=8.5, length=0)
    return figure, axes


def _legend(axes, columns=3):
    axes.legend(frameon=False, fontsize=8.5, labelcolor=TEXT, loc="upper left", bbox_to_anchor=(0, -0.14),
                ncol=columns)


def _finish(figure, axes, title, y_label, legend=False, columns=3):
    axes.set_title(title, loc="left", pad=10)
    axes.set_ylabel(y_label, fontsize=8.5)
    if legend:
        _legend(axes, columns)
    figure.autofmt_xdate(rotation=0, ha="center")
    figure.tight_layout()
    return figure


def daily_sales_chart(daily, title="Daily sales (units)"):
    """Daily history with a 7-day average line on top (same unit, one axis)."""
    figure, axes = _new_figure()
    axes.plot(daily["date"], daily["quantity"], color=NAVY, linewidth=0.8, alpha=0.30, label="Daily units sold")
    rolling = daily["quantity"].rolling(7).mean()
    axes.plot(daily["date"], rolling, color=NAVY, linewidth=2, label="7-day average")
    axes.set_ylim(bottom=0)
    return _finish(figure, axes, title, "Units", legend=True)


def weekday_average_chart(daily):
    """Average units per weekday (simple exploratory data analysis)."""
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    weekdays = [day.weekday() for day in daily["date"]]
    table = daily.assign(weekday=weekdays).groupby("weekday")["quantity"].mean()
    figure, axes = _new_figure(width=6, height=3.2)
    bars = axes.bar([names[number] for number in table.index], table.values, color=NAVY, width=0.6)
    axes.bar_label(bars, fmt="%.1f", fontsize=8, color=MUTED, padding=2)
    axes.set_ylim(0, max(table.values) * 1.18)
    return _finish(figure, axes, "Average units sold per weekday", "Units per day")


def monthly_average_chart(daily):
    """Average units per day for each calendar month."""
    months = [day.month for day in daily["date"]]
    table = daily.assign(month=months).groupby("month")["quantity"].mean()
    labels = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    figure, axes = _new_figure(width=6, height=3.2)
    axes.bar([labels[number - 1] for number in table.index], table.values, color=NAVY, width=0.6)
    return _finish(figure, axes, "Average units sold per day, by month", "Units per day")


def forecast_chart(daily, forecast_table, days_of_history=90, number_of_days=30):
    """Recent history (navy) followed by the forecast (teal/blue) in a shaded 'future' area."""
    figure, axes = _new_figure(height=3.9)
    recent = daily.tail(days_of_history)
    axes.plot(recent["date"], recent["quantity"], color=NAVY, linewidth=1.6, label="Actual sales (history)")
    future = forecast_table.head(number_of_days)
    axes.axvspan(future["date"].iloc[0], future["date"].iloc[-1], color=TEAL_LIGHT, alpha=0.08, linewidth=0)
    if "Linear Regression" in future.columns:
        axes.plot(future["date"], future["Linear Regression"], color=TEAL, linewidth=2.2,
                  label="Linear Regression forecast")
        axes.plot(future["date"], future["Random Forest"], color=BLUE, linewidth=2.2, linestyle="--",
                  label="Random Forest forecast")
    else:
        # Saved forecasts only keep the chosen model's values.
        axes.plot(future["date"], future["predicted_quantity"], color=TEAL, linewidth=2.2,
                  label="AI forecast (chosen model)")
    axes.axvline(future["date"].iloc[0], color=MUTED, linewidth=1, linestyle=":")
    top = max(recent["quantity"].max(), future.select_dtypes("number").max().max())
    axes.text(future["date"].iloc[0], top * 1.12, "  forecast →", color=TEAL, fontsize=8.5, fontweight="bold",
              va="top")
    axes.set_ylim(0, top * 1.15)
    return _finish(figure, axes, f"Last {days_of_history} days of sales and {number_of_days}-day AI forecast (estimate)",
                   "Units", legend=True)


def actual_vs_predicted_chart(test_table):
    """Held-out test period: real sales vs the two models' 30-day-block forecasts."""
    figure, axes = _new_figure(height=3.9)
    axes.plot(test_table["date"], test_table["actual"], color=NAVY, linewidth=1.5, label="Actual sales")
    axes.plot(test_table["date"], test_table["Linear Regression"], color=TEAL, linewidth=1.8, label="Linear Regression")
    axes.plot(test_table["date"], test_table["Random Forest"], color=BLUE, linewidth=1.8, linestyle="--",
              label="Random Forest")
    axes.set_ylim(bottom=0)
    return _finish(figure, axes, "Test period: actual vs predicted (days the models never trained on)", "Units",
                   legend=True)


def model_comparison_chart(comparison):
    """Grouped bars of MAE and RMSE for each model variant (lower = better)."""
    figure, axes = _new_figure(width=6.6, height=3.9)
    positions = list(range(len(comparison)))
    bar_width = 0.38
    mae_bars = axes.bar([position - bar_width / 2 for position in positions], comparison["MAE"],
                        width=bar_width - 0.03, color=TEAL, label="MAE")
    rmse_bars = axes.bar([position + bar_width / 2 for position in positions], comparison["RMSE"],
                         width=bar_width - 0.03, color=NAVY, label="RMSE")
    axes.bar_label(mae_bars, fmt="%.2f", fontsize=7.5, color=MUTED, padding=2)
    axes.bar_label(rmse_bars, fmt="%.2f", fontsize=7.5, color=MUTED, padding=2)
    axes.set_xticks(positions)
    axes.set_xticklabels([name.replace(" (", "\n(") for name in comparison["Model"]], fontsize=8)
    axes.set_ylim(0, max(comparison["RMSE"].max(), comparison["MAE"].max()) * 1.2)
    axes.set_title("Test error of each model (lower is better)", loc="left", pad=10)
    axes.set_ylabel("Units per day", fontsize=8.5)
    axes.legend(frameon=False, fontsize=8.5, labelcolor=TEXT, loc="upper right", ncol=2)
    figure.tight_layout()
    return figure


def feature_importance_chart(importance):
    """Horizontal bars: which features the Random Forest relied on most (teal = AI result)."""
    table = importance.sort_values("importance")
    figure, axes = plt.subplots(figsize=(7, 3.6))
    figure.patch.set_facecolor("white")
    bars = axes.barh(table["feature"], table["importance"], color=TEAL, height=0.62)
    axes.bar_label(bars, fmt="%.3f", fontsize=8, color=MUTED, padding=3)
    axes.grid(axis="x", color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)
    for side in ["top", "right", "bottom"]:
        axes.spines[side].set_visible(False)
    axes.spines["left"].set_color(GRID)
    axes.tick_params(colors=TEXT, labelsize=8.5, length=0)
    axes.set_xlim(0, table["importance"].max() * 1.18)
    axes.set_title("Random Forest feature importance (shares add up to 1.0)", loc="left", pad=10)
    axes.set_xlabel("Importance", fontsize=8.5)
    figure.tight_layout()
    return figure


def stock_status_chart(reorder_table, width=9):
    """Stacked bars per medicine: usable (green), at-risk (amber, hatched) and expired (red) units."""
    table = reorder_table.dropna(subset=["usable_units"])
    figure, axes = _new_figure(width=width, height=3.9)
    names = list(table["medicine_id"])
    usable = [int(value) for value in table["usable_units"]]
    at_risk = [int(value) for value in table["at_risk_units"]]
    expired = [int(value) for value in table["expired_units"]]
    bottom_for_expired = [usable[i] + at_risk[i] for i in range(len(usable))]
    axes.bar(names, usable, color=STATUS_GOOD, width=0.62, label="Usable (expected to sell in time)",
             edgecolor="white", linewidth=1.5)
    axes.bar(names, at_risk, bottom=usable, color=STATUS_WARNING, width=0.62, label="At risk of expiring unsold",
             edgecolor="white", linewidth=1.5, hatch="///")
    axes.bar(names, expired, bottom=bottom_for_expired, color=STATUS_CRITICAL, width=0.62, label="Expired",
             edgecolor="white", linewidth=1.5)
    return _finish(figure, axes, "Stock status by medicine (estimate)", "Units", legend=True,
                   columns=3 if width >= 8 else 2)


def total_sales_chart(daily_totals, title, width=9):
    """Total units sold per day across all medicines (navy = real data)."""
    figure, axes = _new_figure(width=width, height=3.9)
    axes.fill_between(daily_totals["date"], daily_totals["quantity"], color=NAVY, alpha=0.07, linewidth=0)
    axes.plot(daily_totals["date"], daily_totals["quantity"], color=NAVY, linewidth=2)
    axes.set_ylim(bottom=0)
    return _finish(figure, axes, title, "Units")
