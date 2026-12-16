# Finance AI evaluation results

## Forecast backtest

Mean absolute error in synthetic USD across July to December 2025. Every forecast uses the same horizon and only information that would have been available before its target month.

| Scope | Last month | Same month last year | Pooled regression |
| --- | ---: | ---: | ---: |
| Engineering (AI-001) | $12,954.17 | $4,416.67 | $4,885.67 |
| All cost centers | $32,764.17 | $10,416.67 | $13,459.50 |

Same-month-last-year had the lowest error in both scopes. The seeded series has a recurring seasonal pattern, and the December capacity event is intentionally difficult for methods relying on past spend. For engineering in December, actual spend was $163,425 and the seasonal and regression forecasts were $146,550 and $144,692 respectively. The backtest is a reproducible synthetic experiment.

## Routing evaluation

Run locally with Qwen2.5-0.5B-Instruct Q4_K_M under llama.cpp b13024. Model responses were generated live on CPU with temperature set to zero. [Model card](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) · [Server documentation](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)

| Router | Exact plan | Execution status | Tool sequence | Exact amount |
| --- | ---: | ---: | ---: | ---: |
| Deterministic rules | 25/25 | 25/25 | 25/25 | 6/6 |
| Live model, basic instructions | 3/25 | 15/25 | 10/25 | 2/6 |
| Live model, four examples plus restricted period values | 2/25 | 17/25 | 6/25 | 0/6 |

The development questions were visible while writing the rules. The rules' result is a regression check for this supported set. On the combined engineering question (q01), the basic model returned only the variance. The example-based model picked a forecast for the wrong cost center. Both returned structured output, illustrating how valid JSON can still contain a wrong decision. The example experiment changed two inputs together, so it does not isolate which change caused the drop.

The exact amount metric checks six labeled cases, including failures to produce an amount when expected. This design renders all calculations in Python from validated SQL or forecast output. It does not evaluate freeform financial commentary. A model can still choose the wrong rows, which is why exact plan and tool sequence are measured separately.

```sh
python3 evaluate.py
python3 evaluate.py --llama-server
python3 evaluate.py --llama-server --examples
```
