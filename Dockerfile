FROM python:3.12-slim
WORKDIR /app
COPY reconcile.py .
COPY examples/ examples/
ENTRYPOINT ["python", "reconcile.py"]
CMD ["examples/ledger.csv", "examples/statement.csv"]
