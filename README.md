# Broker Statement Reconciliation

Compare a trade ledger against a broker export and trace each discrepancy back to the original CSV rows. The starter normalizes two CSV layouts, combines partial fills by order, and reports differences in quantity, gross amount, fees, and cash using decimal arithmetic.

## Run the synthetic demo

```sh
docker build -t broker-reconciliation .
docker run --rm --network none broker-reconciliation
```

The first order matches even though the broker splits it into two fills and repeats a row. The second order exposes a missing commission. The output shows the contributing rows and the exact cash difference.

For your own local inputs, run `python reconcile.py ledger.csv statement.csv`. The synthetic fixtures show the required column names. Store private statements outside the repository. Each file must have unique execution IDs, with exact repeated rows safely ignored. Order references must be shared between the two exports, and both files must use the same currency.

## Next development milestone

Review trades whose exports lack a shared order reference. Add candidate matching and an explicit review step for ambiguous matches.

## License

This project is available under the [MIT License](LICENSE).
