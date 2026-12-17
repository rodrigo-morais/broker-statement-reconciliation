"""Reconcile local trade exports at the order level."""

import argparse
import csv
import json
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

LEDGER_COLUMNS = ("fill_id", "order_id", "symbol", "side", "quantity", "gross", "fee")
STATEMENT_COLUMNS = ("execution", "reference", "ticker", "direction", "units", "value", "commission")
SIDES = {"B": "BUY", "BUY": "BUY", "S": "SELL", "SELL": "SELL"}


@dataclass(frozen=True)
class Fill:
    order_id: str
    symbol: str
    side: str
    quantity: Decimal
    gross: Decimal
    fee: Decimal
    source_row: int = field(compare=False)

    @property
    def cash(self):
        return (self.gross if self.side == "SELL" else -self.gross) - self.fee


def read_fills(path, columns):
    by_id = {}
    duplicates = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not set(columns).issubset(reader.fieldnames or ()):
            raise ValueError(f"{path}: expected columns {', '.join(columns)}")
        for row in reader:
            location = f"{path}:{reader.line_num}"
            fields = [(row[column] or "").strip() for column in columns]
            fill_id, order_id, symbol, direction, *values = fields
            if not all(fields) or direction.upper() not in SIDES:
                raise ValueError(f"{location}: incomplete fill or invalid side")
            quantity, gross, fee = (Decimal(value) for value in values)
            if not all(value.is_finite() for value in (quantity, gross, fee)):
                raise ValueError(f"{location}: quantities and money must be finite")
            if quantity <= 0 or gross < 0 or fee < 0:
                raise ValueError(f"{location}: invalid quantity, gross amount, or fee")
            fill = Fill(order_id, symbol.upper(), SIDES[direction.upper()], quantity, gross, fee, reader.line_num)
            prior = by_id.get(fill_id)
            if prior is None:
                by_id[fill_id] = fill
            elif prior == fill:
                duplicates.append({"fill_id": fill_id, "row": reader.line_num})
            else:
                raise ValueError(f"{location}: conflicting copies of fill {fill_id}")
    return by_id.values(), duplicates


def group_by_order(fills):
    orders = defaultdict(list)
    for fill in fills:
        orders[fill.order_id, fill.symbol, fill.side].append(fill)
    return orders


def totals(fills):
    return {
        label: sum((getattr(fill, label) for fill in fills), Decimal(0))
        for label in ("quantity", "gross", "fee", "cash")
    }


def render_amounts(amounts):
    return {label: format(value, "f") for label, value in amounts.items()}


def reconcile(ledger_path, statement_path):
    ledger, ledger_duplicates = read_fills(ledger_path, LEDGER_COLUMNS)
    statement, statement_duplicates = read_fills(statement_path, STATEMENT_COLUMNS)
    ledger_orders = group_by_order(ledger)
    statement_orders = group_by_order(statement)
    orders = []
    for key in sorted(ledger_orders.keys() | statement_orders.keys()):
        order_id, symbol, side = key
        left = ledger_orders.get(key, [])
        right = statement_orders.get(key, [])
        expected = totals(left)
        observed = totals(right)
        delta = {label: observed[label] - value for label, value in expected.items()}
        status = "matched"
        if not left:
            status = "missing_from_ledger"
        elif not right:
            status = "missing_from_statement"
        elif any(delta.values()):
            status = "mismatch"
        orders.append({
            "order_id": order_id,
            "symbol": symbol,
            "side": side,
            "status": status,
            "ledger_rows": [fill.source_row for fill in left],
            "statement_rows": [fill.source_row for fill in right],
            "ledger": render_amounts(expected),
            "statement": render_amounts(observed),
            "statement_minus_ledger": render_amounts(delta),
        })
    return {
        "orders": orders,
        "ignored_duplicates": {"ledger": ledger_duplicates, "statement": statement_duplicates},
        "cash": {"ledger": format(totals(ledger)["cash"], "f"), "statement": format(totals(statement)["cash"], "f")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("statement", type=Path)
    args = parser.parse_args()
    try:
        result = reconcile(args.ledger, args.statement)
    except (OSError, ValueError, ArithmeticError, csv.Error) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
