"""A small, explainable model that learns from prior closed months."""

import statistics


def benchmark(conn, as_of, center="ALL"):
    """Compare three one-month-ahead forecasts, using the same test months."""
    rows = conn.execute("""
        SELECT month, cost_center, budget_usd, actual_usd
        FROM monthly_spend WHERE month <= ? ORDER BY month, cost_center
    """, (as_of,)).fetchall()
    panel = {}
    for month, code, budget, actual in rows:
        panel.setdefault(month, {})[code] = (budget, actual)
    months = list(panel)
    if not months or months[-1] != as_of or len(months) < 24:
        return None

    codes = list(panel[as_of]) if center == "ALL" else [center]
    def predict(target):
        # Training target and its seasonal feature must both predate target.
        training = [
            (panel[months[i - 12]][code][1] / panel[months[i - 12]][code][0] - 1,
             panel[months[i]][code][1] / panel[months[i]][code][0] - 1)
            for i in range(12, target) for code in panel[months[i]]
        ]
        predictors, targets = zip(*training)
        slope, intercept = statistics.linear_regression(predictors, targets)
        result = {"last_month": 0, "seasonal": 0, "regression": 0}
        for code in codes:
            old_budget, old_actual = panel[months[target - 12]][code]
            last_budget, last_actual = panel[months[target - 1]][code]
            # Most recent closed budget is a proxy when the future plan is unknown.
            budget = last_budget
            result["last_month"] += last_actual
            result["seasonal"] += old_actual
            result["regression"] += round(budget * (1 + intercept + slope * (old_actual / old_budget - 1)))
        return result

    scores = []
    for index in range(len(months) - 6, len(months)):
        actual = sum(panel[months[index]][code][1] for code in codes)
        scores.append({"month": months[index], "actual_usd": actual, **predict(index)})
    predictions = predict(len(months))
    mae = {
        key: round(statistics.mean(abs(row[key] - row["actual_usd"]) for row in scores), 2)
        for key in predictions
    }
    year, month = map(int, as_of.split("-"))
    return {
        "target": f"{year + (month == 12):04d}-{month % 12 + 1:02d}",
        "as_of": as_of,
        "forecast_usd": predictions,
        "mae_usd": mae,
        "backtest": scores,
        "next_month_budget_assumption": "last closed month budget",
    }
