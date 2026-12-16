"""Score routing, executed tools, and hand-checked amounts on a fixed question set."""

import argparse
import json
from contextlib import closing
from pathlib import Path

from analyst import answer, model_route, open_demo, rules

EXPECTED_TOOLS = {
    "variance": ["variance"], "drivers": ["variance", "drivers"], "forecast": ["forecast"],
    "drivers_and_forecast": ["variance", "drivers", "forecast"], "clarify": [],
}


def run(route=rules, name="rules"):
    cases = [json.loads(line) for line in Path(__file__).with_name("eval_cases.jsonl").read_text().splitlines()]
    results = []
    with closing(open_demo()) as conn:
        for case in cases:
            output = answer(conn, case["question"], route=route)
            plan = output.get("plan", {})
            expected_tools = EXPECTED_TOOLS[case["operation"]]
            route_ok = (output["status"] == "clarify" if case["operation"] == "clarify" else
                        all(plan.get(field) == case[field] for field in ("operation", "center", "period")))
            expected_amount = case.get("variance_usd")
            actual_amount = output.get("evidence", {}).get("variance", {}).get("variance_usd")
            results.append({
                "id": case["id"], "route_ok": route_ok,
                "status_ok": output["status"] == case["status"],
                "tools_ok": output["tools"] == expected_tools,
                "amount_ok": None if expected_amount is None else actual_amount == expected_amount,
                "expected": {k: v for k, v in case.items() if k != "id"},
                "actual": {"status": output["status"], "plan": plan,
                           "tools": output["tools"], "variance_usd": actual_amount},
            })
    fields = ("route_ok", "status_ok", "tools_ok", "amount_ok")
    return {"router": name, "cases": len(results), "scores": {
        field: {"passed": sum(r[field] is True for r in results),
                "total": sum(r[field] is not None for r in results)}
        for field in fields
    }, "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--llama-server", action="store_true")
    parser.add_argument("--ollama-model")
    parser.add_argument("--examples", action="store_true", help="Test the alternate example-based prompt")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.llama_server and args.ollama_model:
        parser.error("Choose one model provider.")
    if args.examples and not (args.llama_server or args.ollama_model):
        parser.error("--examples requires a model provider.")
    route, name = rules, "rules"
    if args.llama_server:
        name = "llama-server"
        route = lambda question: model_route(question, "http://127.0.0.1:8080/v1/chat/completions",
                                             "local", "llama", examples=args.examples)
    elif args.ollama_model:
        name = args.ollama_model
        route = lambda question: model_route(question, "http://127.0.0.1:11434/api/generate",
                                             args.ollama_model, "ollama", examples=args.examples)
    if args.examples:
        name += " with examples"
    report = run(route, name)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for metric, score in report["scores"].items():
            print(f"{name} {metric}: {score['passed']}/{score['total']}")
        for row in report["results"]:
            if False in (row["route_ok"], row["status_ok"], row["tools_ok"], row["amount_ok"]):
                print(row["id"], row["actual"], "expected", row["expected"])


if __name__ == "__main__":
    main()
