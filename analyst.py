"""Traceable finance workflow. A router chooses tools; Python owns the figures."""

import argparse
import json
import re
import sqlite3
import urllib.request
from contextlib import closing

from finance import money, seed
from forecast import benchmark

OPERATIONS = ("variance", "drivers", "forecast", "drivers_and_forecast", "clarify")
ALIASES = {
    "AI-001": ("ai-001", "engineering", "research", "deep learning"),
    "GF-202": ("gf-202", "geforce", "driver development"),
    "OV-303": ("ov-303", "omniverse", "platform"),
    "AU-404": ("au-404", "automotive", "robotics"),
}
DEMO = "Why did engineering overspend last quarter, and what should we expect next month?"
MONTH = re.compile(r"\b\d{4}-(?:0[1-9]|1[0-2])\b")
CENTERS_ALLOWED = ("ALL", *ALIASES)


def open_demo():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    seed(conn)
    conn.executescript("""
        CREATE TABLE ledger (
            evidence_id TEXT PRIMARY KEY, month TEXT NOT NULL,
            center TEXT NOT NULL, category TEXT NOT NULL,
            plan_usd INTEGER NOT NULL, actual_usd INTEGER NOT NULL, note TEXT,
            FOREIGN KEY (month, center) REFERENCES monthly_spend(month, cost_center)
        );
        INSERT INTO ledger
        SELECT month || '/' || cost_center || '/staffing', month, cost_center, 'Staffing',
               budget_usd * 65 / 100, budget_usd * 65 / 100, NULL FROM monthly_spend
        UNION ALL
        SELECT month || '/' || cost_center || '/cloud', month, cost_center, 'Cloud compute',
               budget_usd * 20 / 100,
               budget_usd * 20 / 100 + CASE WHEN month = '2025-12' AND cost_center = 'AI-001'
                                            THEN 14500 ELSE 0 END,
               CASE WHEN month = '2025-12' AND cost_center = 'AI-001'
                    THEN 'Synthetic scenario event: one-time model-training capacity allocation.' END
        FROM monthly_spend
        UNION ALL
        SELECT month || '/' || cost_center || '/equipment', month, cost_center, 'Equipment',
               budget_usd - budget_usd * 65 / 100 - budget_usd * 20 / 100,
               actual_usd - budget_usd * 65 / 100 - budget_usd * 20 / 100
               - CASE WHEN month = '2025-12' AND cost_center = 'AI-001' THEN 14500 ELSE 0 END,
               NULL FROM monthly_spend;
        PRAGMA query_only = ON;
    """)
    return conn


def rules(question):
    """A deliberately simple baseline to compare against the model."""
    lower = question.lower()
    centers = [code for code, terms in ALIASES.items()
               if any(re.search(r"\b" + re.escape(term) + r"\b", lower) for term in terms)]
    months = MONTH.findall(lower)
    period = months[0] if months else "quarter" if "quarter" in lower else "month"
    driver = bool(re.search(r"\b(why|driver|drivers|drove|explain|breakdown|contributed)\b", lower))
    future = bool(re.search(r"\b(forecast|predict|outlook|next month)\b", lower))
    variance = bool(re.search(r"\b(budget|variance|overspend|overrun|actual|spend)\b", lower))
    operation = "clarify"
    if len(centers) <= 1 and len(set(months)) <= 1 and not re.search(
        r"\b(delete|update|drop|change|marketing|legal|revenue|stock|compare)\b", lower
    ):
        if driver and future:
            operation = "drivers_and_forecast"
        elif driver:
            operation = "drivers"
        elif future:
            operation = "forecast"
        elif variance:
            operation = "variance"
    return {"operation": operation, "center": centers[0] if len(centers) == 1 else "ALL",
            "period": period}


def model_route(question, url, model, provider, examples=False):
    schema = {
        "type": "object",
        "properties": {
            "operation": {"type": "string", "enum": list(OPERATIONS)},
            "center": {"type": "string", "enum": list(CENTERS_ALLOWED)},
            "period": {"type": "string"},
        },
        "required": ["operation", "center", "period"], "additionalProperties": False,
    }
    system = (
        "Route a synthetic finance question to a read-only tool. "
        "variance=budget vs actual, drivers=why/which categories, forecast=next month spend, "
        "drivers_and_forecast=both drivers and forecast. Clarify on unsupported requests, edits, "
        "unknown departments, center comparisons or ambiguous questions. "
        "Centers: AI-001 engineering/research, GF-202 GeForce, OV-303 Omniverse, "
        "AU-404 automotive/robotics, ALL if none. Period: quarter for last quarter, "
        "explicit YYYY-MM if given, otherwise month. Never calculate figures."
    )
    if examples:
        schema["properties"]["period"]["enum"] = list(dict.fromkeys(
            [*MONTH.findall(question), "month", "quarter"]))
        system += (
            ' Examples: "Explain the platform overrun" -> '
            '{"operation":"drivers","center":"OV-303","period":"month"}. '
            '"Why was research over budget, and predict next month" -> '
            '{"operation":"drivers_and_forecast","center":"AI-001","period":"month"}. '
            '"Estimate next month for the whole company" -> '
            '{"operation":"forecast","center":"ALL","period":"month"}. '
            '"Show me payroll for legal" -> '
            '{"operation":"clarify","center":"ALL","period":"month"}.'
        )
    if provider == "ollama":
        payload = {"model": model, "stream": False, "format": schema, "system": system,
                   "prompt": question, "options": {"temperature": 0, "num_predict": 100}}
    else:
        payload = {"model": model, "temperature": 0, "max_tokens": 100,
                   "messages": [{"role": "system", "content": system},
                                {"role": "user", "content": question}],
                   "response_format": {"type": "json_schema", "schema": schema}}
    request = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                    headers={"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=30) as reply:
        output = json.load(reply)
    content = (output["response"] if provider == "ollama" else
               output["choices"][0]["message"]["content"])
    return json.loads(content)


def valid_plan(plan):
    return (isinstance(plan, dict) and set(plan) == {"operation", "center", "period"}
            and plan["operation"] in OPERATIONS and plan["center"] in CENTERS_ALLOWED
            and isinstance(plan["period"], str)
            and (plan["period"] in ("month", "quarter") or MONTH.fullmatch(plan["period"])))


def period_range(as_of, period):
    if period != "quarter":
        return (as_of, as_of) if period == "month" else (period, period)
    year, month = map(int, as_of.split("-"))
    end = month // 3 * 3
    if end == 0:
        year, end = year - 1, 12
    return f"{year:04d}-{end - 2:02d}", f"{year:04d}-{end:02d}"


def variance_tool(conn, start, end, center):
    rows = list(map(dict, conn.execute("""
        SELECT evidence_id, category, plan_usd, actual_usd, note
        FROM ledger WHERE month BETWEEN ? AND ? AND (? = 'ALL' OR center = ?)
        ORDER BY evidence_id
    """, (start, end, center, center))))
    if not rows:
        return None
    budget = sum(row["plan_usd"] for row in rows)
    actual = sum(row["actual_usd"] for row in rows)
    return {"budget_usd": budget, "actual_usd": actual, "variance_usd": actual - budget,
            "rows": rows}


def driver_tool(rows):
    categories = {}
    for row in rows:
        group = categories.setdefault(row["category"], {"variance_usd": 0, "evidence_ids": []})
        group["variance_usd"] += row["actual_usd"] - row["plan_usd"]
        group["evidence_ids"].append(row["evidence_id"])
    return dict(sorted(categories.items(), key=lambda pair: -abs(pair[1]["variance_usd"])))


def answer(conn, question, as_of="2025-12", route=rules):
    if not MONTH.fullmatch(as_of):
        raise ValueError("Use a closing month in YYYY-MM form.")
    try:
        plan = route(question)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        return {"status": "router_error", "tools": [], "brief": [f"Router failed: {type(exc).__name__}."]}
    if not valid_plan(plan):
        return {"status": "invalid_plan", "tools": [], "brief": [
            "The router returned a plan outside the supported schema."]}
    if plan["operation"] == "clarify":
        return {"status": "clarify", "tools": [], "brief": [
            "Specify one cost center (or all), a period, and whether you want variance, drivers or a forecast."]}
    op, center, period = plan["operation"], plan["center"], plan["period"]
    start, end = period_range(as_of, period)
    evidence, lines, tools = {}, [], []
    if op != "forecast":
        tools.append("variance")
        data = variance_tool(conn, start, end, center) if end <= as_of else None
        if data is None:
            return {"status": "no_data", "plan": plan, "tools": tools,
                    "brief": [f"No available closed ledger for {start} through {end}."]}
        evidence["variance"] = data
        lines.append(f"{center}, {start} to {end}: actual {money(data['actual_usd'])} "
                     f"versus plan {money(data['budget_usd'])}; variance {money(data['variance_usd'])}.")
        if op in ("drivers", "drivers_and_forecast"):
            tools.append("drivers")
            evidence["drivers"] = driver_tool(data["rows"])
            for category, group in evidence["drivers"].items():
                lines.append(f"{category}: {money(group['variance_usd'])} "
                             f"[{', '.join(group['evidence_ids'])}].")
            notes = [f"{r['note']} [{r['evidence_id']}]" for r in data["rows"] if r["note"]]
            lines.extend(notes or ["No scenario event documents a cause for this period."])
    status = "ok"
    if op in ("forecast", "drivers_and_forecast"):
        tools.append("forecast")
        cutoff = as_of if period in ("month", "quarter") else period
        forecast = benchmark(conn, cutoff, center) if cutoff <= as_of else None
        if forecast:
            evidence["forecast"] = forecast
            lines.append(f"{forecast['target']} regression forecast: {money(forecast['forecast_usd']['regression'])}.")
            lines.append("Six-month MAE: " + ", ".join(f"{k} {money(v)}" for k, v in forecast["mae_usd"].items()))
        else:
            status = "partial" if evidence else "no_data"
            lines.append("The forecast needs at least 24 closed months in the demo history.")
    return {"status": status, "plan": plan, "tools": tools, "evidence": evidence, "brief": lines}


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="?", default=DEMO)
    parser.add_argument("--as-of", default="2025-12")
    parser.add_argument("--ollama-model")
    parser.add_argument("--llama-server", action="store_true", help="Use a local llama-server on port 8080")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.llama_server and args.ollama_model:
        parser.error("Choose one model provider.")
    route = rules
    if args.ollama_model:
        route = lambda question: model_route(question, "http://127.0.0.1:11434/api/generate",
                                             args.ollama_model, "ollama")
    elif args.llama_server:
        route = lambda question: model_route(question, "http://127.0.0.1:8080/v1/chat/completions",
                                             "local", "llama")
    with closing(open_demo()) as conn:
        try:
            result = answer(conn, args.question, args.as_of, route)
        except ValueError as exc:
            parser.error(str(exc))
    print(json.dumps(result, indent=2) if args.json else "\n".join(result["brief"]))


if __name__ == "__main__":
    cli()
