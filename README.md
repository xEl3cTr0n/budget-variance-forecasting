# Budget Variance & Forecasting Assistant

## Start here

The guided upgrade lives in [LEARN.md](LEARN.md) and [Finance_AI_Lab.ipynb](Finance_AI_Lab.ipynb). Start with the ledger reconciliation, then trace a question from routing through SQL, forecasting, and the final brief. The lab can run locally or in Colab using the [source bundle](Finance_AI_Colab_Files.zip). See [RESULTS.md](RESULTS.md) for the measured outcomes.

```sh
python3 analyst.py
python3 analyst.py "What was the GeForce budget variance in 2025-12?" --json
python3 evaluate.py
python3 -m unittest -v
```

The upgraded demo adds a read-only synthetic ledger, four tool paths, evidence IDs, and a pooled linear regression compared with both prior baselines. Every forecast in the six-month evaluation uses only data from earlier months. The next-month budget is proxied by the last closed month's plan in both the demo and backtest. The optional model chooses the plan, and Python validates it, runs the tools, and produces the financial claims.

For a live model run, start a local Ollama server with your chosen model and run `python3 evaluate.py --ollama-model YOUR_INSTALLED_MODEL`. A local llama.cpp server bound to port 8080 also works with `python3 evaluate.py --llama-server`. The evaluation displays routing, tool selection, completion status, and exact amounts for six hand-checked cases. The test questions are a small synthetic teaching set.

To run the offline demo in Docker, use `docker build -t finance-variance .` and then `docker run --rm finance-variance`. GitHub Actions is configured for the offline suite.

## Original one-month demo

A Python and SQLite portfolio project for a finance analyst asking which cost centers are over budget and what total spend might look like next month. It extends the cost-center idea from the Silicon Sampling Internal Demand Optimization Engine with a separate monthly planning model and synthetic data. The demo has 36 months of budgets and actuals for four cost centers. All dollar amounts are simulated.

## Run the demo

Requires Python 3.10 or newer. The core demo and tests use the standard library.

```sh
python3 finance.py
python3 finance.py --month 2025-11 --json
python3 -m unittest -v
```

**Analyst question.** Which department had the largest December variance, and what's the January outlook?

```text
2025-12 total actual minus budget: $51,105.00.
Deep Learning Research [AI-001] was over budget by $29,625.00
(actual $163,425.00, plan $133,800.00).
2026-01 seasonal forecast: $282,380.00.
Rolling MAE over 2025-07 to 2025-12: $10,416.67 seasonal,
$32,764.17 last-month baseline.
```

SQLite computes actual minus budget and ranks departments by absolute variance. Python tests two one-month-ahead forecasting rules on the same six months. The seasonal rule uses actual spend from the same calendar month one year earlier. The baseline uses the immediately preceding month. The backtest uses only earlier months for each prediction and stops at the requested reporting month. The synthetic data includes an annual pattern, so this comparison illustrates the evaluation method.

## Optional local language model

With [Ollama](https://docs.ollama.com/api/generate) running locally and a model already installed, replace `YOUR_INSTALLED_MODEL` with its name:

```sh
python3 finance.py --ollama-model YOUR_INSTALLED_MODEL \
  --question "How did GeForce Driver Development perform against budget?" --json
```

The model selects a cost-center code from a structured list. Python writes the brief from the matching SQL row and computed forecast. The CLI uses its rule-based summary if the model is unavailable or returns an invalid code. The optional integration has automated tests for valid responses, invalid codes, and timeouts using a simulated model response.

The included GitHub Actions workflow runs the tests and a CLI smoke check when this folder is used as the root of a GitHub repository.
