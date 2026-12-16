"""Run a synthetic cost-center variance report and monthly forecast."""

import argparse
import json
import sqlite3
import statistics
import urllib.request
from contextlib import closing
from pathlib import Path


CENTERS = (
    ("AI-001", "Deep Learning Research", 125_000),
    ("GF-202", "GeForce Driver Development", 72_000),
    ("OV-303", "Omniverse Platform", 58_000),
    ("AU-404", "Automotive and Robotics", 49_000),
)
SEASON = (-8, -4, 1, 3, -2, 5, 2, -3, 8, 0, 4, 12)


def seed(conn):
    """Create 36 months of synthetic USD inputs in a fresh database."""
    conn.executescript(Path(__file__).with_name("schema.sql").read_text())
    with conn:
        conn.executemany("INSERT INTO cost_centers VALUES (?, ?)", (
            (code, name) for code, name, _ in CENTERS
        ))
        for index in range(36):
            year, offset = divmod(index, 12)
            month = f"{2023 + year:04d}-{offset + 1:02d}"
            for rank, (code, _, base) in enumerate(CENTERS):
                plan = base + 2_000 * year + 400 * SEASON[offset]
                noise = ((index * 13 + rank * 7) % 9 - 4) * 125
                spike = 14_500 if index == 35 and rank == 0 else 0
                actual = plan + (base // 100) * SEASON[offset] + noise + spike
                conn.execute("INSERT INTO monthly_spend VALUES (?, ?, ?, ?)",
                             (month, code, plan, actual))


def report(conn, month):
    variance = [dict(row) for row in conn.execute("""
        SELECT cost_center, department, budget_usd, actual_usd, variance_usd
        FROM department_variances WHERE month = ?
        ORDER BY ABS(variance_usd) DESC, cost_center
    """, (month,))]
    if not variance:
        raise ValueError(f"No synthetic data for {month}. Use 2023-01 through 2025-12.")
    history = conn.execute("""
        SELECT month, SUM(actual_usd) AS actual FROM monthly_spend
        WHERE month <= ? GROUP BY month ORDER BY month
    """, (month,)).fetchall()
    values = [row["actual"] for row in history]
    forecast = None
    if len(values) >= 18:
        # Each of the six predictions uses only months before its target.
        test = range(len(values) - 6, len(values))
        def mae(lag):
            return round(statistics.mean(abs(values[i] - values[i - lag]) for i in test), 2)

        year, number = map(int, month.split("-"))
        next_month = f"{year + (number == 12):04d}-{number % 12 + 1:02d}"
        forecast = {
            "target_month": next_month,
            "seasonal_naive_usd": values[-12],
            "last_month_baseline_usd": values[-1],
            "seasonal_mae_usd": mae(12),
            "baseline_mae_usd": mae(1),
            "test_start": history[-6]["month"],
            "test_end": history[-1]["month"],
        }
    return {"month": month, "department_variances": variance, "forecast": forecast}


def money(amount):
    return f"${amount:,.2f}" if amount >= 0 else f"-${abs(amount):,.2f}"


def brief(data, focus=None):
    rows = data["department_variances"]
    selected = next((r for r in rows if r["cost_center"] == focus), rows[0])
    direction = ("over budget" if selected["variance_usd"] > 0 else
                 "under budget" if selected["variance_usd"] < 0 else "on budget")
    total = sum(r["variance_usd"] for r in rows)
    lines = [
        f"{data['month']} total actual minus budget: {money(total)}.",
        f"{selected['department']} [{selected['cost_center']}] was {direction} "
        f"by {money(abs(selected['variance_usd']))} "
        f"(actual {money(selected['actual_usd'])}, plan {money(selected['budget_usd'])}).",
    ]
    f = data["forecast"]
    if f:
        lines.append(
            f"{f['target_month']} seasonal forecast: {money(f['seasonal_naive_usd'])}. "
            f"Rolling MAE over {f['test_start']} to {f['test_end']}: "
            f"{money(f['seasonal_mae_usd'])} seasonal, "
            f"{money(f['baseline_mae_usd'])} last-month baseline."
        )
    else:
        lines.append("Forecast evaluation requires at least 18 months of history.")
    return lines


def choose_focus(data, question, model):
    """Let a local model select an evidence row. All reported numbers come from SQL."""
    codes = [row["cost_center"] for row in data["department_variances"]]
    schema = {"type": "object", "properties": {"cost_center": {
        "type": "string", "enum": codes}}, "required": ["cost_center"],
        "additionalProperties": False}
    payload = {
        "model": model, "stream": False, "format": schema,
        "system": "Select the cost center most relevant to the analyst question. "
                  "Use only supplied rows. Return the cost-center code in the required JSON shape.",
        "prompt": json.dumps({"question": question, "evidence": data["department_variances"]}),
        "options": {"temperature": 0},
    }
    request = urllib.request.Request(
        "http://127.0.0.1:11434/api/generate", data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=30) as response:
            selection = json.loads(json.load(response)["response"])["cost_center"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return selection if selection in codes else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--month", default="2025-12", help="Closed month in YYYY-MM")
    parser.add_argument("--question", default="Which department had the largest variance?")
    parser.add_argument("--ollama-model", help="Optional installed model on local Ollama")
    parser.add_argument("--json", action="store_true", help="Include all evidence rows as JSON")
    args = parser.parse_args()
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.row_factory = sqlite3.Row
        seed(conn)
        try:
            data = report(conn, args.month)
        except ValueError as exc:
            parser.error(str(exc))
    selected = choose_focus(data, args.question, args.ollama_model) if args.ollama_model else None
    data["brief_source"] = ("local model evidence selection" if selected else
                            "rule-based fallback" if args.ollama_model else "rule-based")
    data["brief"] = brief(data, selected)
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        print(f"Synthetic finance report ({data['brief_source']})")
        print("\n".join(data["brief"]))


if __name__ == "__main__":
    main()
