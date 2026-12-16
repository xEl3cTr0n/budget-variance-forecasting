# Learn the finance assistant by changing it

Use [Finance_AI_Lab.ipynb](Finance_AI_Lab.ipynb) alongside this guide. The project has a single scenario you can follow end to end. A finance analyst asks why engineering overspent last quarter and what to expect next month.

For Colab, open the notebook through File → Upload notebook, run its first cell, then give it [Finance_AI_Colab_Files.zip](Finance_AI_Colab_Files.zip) when prompted. For local Jupyter, open the notebook from this folder. The setup cell uses the source files already next to the notebook when available.

| Start here | What to be able to explain |
| --- | --- |
| [analyst.py](analyst.py), `open_demo` and `variance_tool` | Why actual minus plan is positive for overspend and how the categorized ledger reconciles to monthly totals |
| [analyst.py](analyst.py), `rules`, `model_route`, and `answer` | How wording becomes a validated plan, and how citations are produced from SQL evidence IDs |
| [forecast.py](forecast.py), `benchmark` | How the model learns the relationship between last year's and this year's percentage overrun, and how the forecast avoids future data |
| [evaluate.py](evaluate.py) and [eval_cases.jsonl](eval_cases.jsonl) | How a correct route, correct tool sequence, and correct dollar amount are scored separately |

## 1. Follow the money

Run `python3 analyst.py --json`. Find the three category totals and confirm that they add to the reported $34,500 overrun. Then find the December cloud row and the event it cites. Explain what the event documents and what remains unexplained by the ledger.

**Your change:** Add one synthetic event to a month and center of your choice. Change both the monthly actual and the category allocation so the totals still reconcile. Write a test asserting your expected dollar amount and evidence ID before you run it. Try the test with a deliberately wrong number so you see it fail.

## 2. Challenge a forecast

Look at the six backtest rows in the notebook. Each row has the actual and three predictions. Pick one month and calculate its absolute error by hand. Find the forecast method with the lowest average error for engineering. Explain why it might differ from the winner across all centers.

The model learns a line with last year's percentage variance as its input and this year's percentage variance as its target. It uses rows from all four cost centers to estimate the slope. The prediction is the latest known budget multiplied by one plus the model's predicted variance rate. In this project, percentages make a larger department's spending easier to compare with a smaller department's.

**Your change:** Add a trailing three-month average as a fourth baseline. Give it the same six test months and only spend known before each prediction. Record the new MAE and a month where the method does poorly. Write down what the baseline assumes about recent spending.

## 3. Run a fair routing experiment

Read three cases in `eval_cases.jsonl`. Before running them, predict their operations, cost centers, and periods. Run `python3 evaluate.py` and compare your predictions. The existing 25 questions are visible development cases. Create five new cases with expected outcomes before changing the router, then set them aside for a small blind test.

**Your change:** Pick an observed model failure from [RESULTS.md](RESULTS.md). Propose one prompt improvement, then compare before and after on the original cases and your blind cases. Report cases that regressed too. Keep the outcome separate from forecast error. The language model routes questions, and the regression forecasts spend.

## 4. Rehearse an interview walkthrough

Use your own words and one concrete example per question:

- Where does the $34,500 come from, and how can a reviewer verify it?
- What would go wrong if a forecasting feature used the target month's actual spend?
- How could the model choose a valid but incorrect tool, and how would your evaluation catch it?
- What did you personally change, what test did you write, and what did the result teach you?

Bring one small code diff and its test output. A change you can explain and reproduce gives you a concrete answer to the last question.
