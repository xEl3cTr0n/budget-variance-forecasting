FROM python:3.12-slim
WORKDIR /app
COPY analyst.py forecast.py finance.py schema.sql evaluate.py eval_cases.jsonl test_*.py ./
CMD ["python", "analyst.py"]
