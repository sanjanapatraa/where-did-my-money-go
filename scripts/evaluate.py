"""Print the resume metrics: categorisation accuracy and forecast MAPE."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sklearn.metrics import accuracy_score  # noqa: E402

from wdmmg.categoriser import evaluate, load_or_train, categorise  # noqa: E402
from wdmmg.forecast import backtest  # noqa: E402
from wdmmg.parser import read_csv  # noqa: E402

if __name__ == "__main__":
    ev = evaluate()
    print(f"Held-out descriptions, known merchants : {ev['seen_merchant_accuracy']:.1%}")
    print(f"Held-out merchants never seen in train : {ev['unseen_merchant_accuracy']:.1%}")
    print(ev["report"])

    stmt = read_csv(ROOT / "data" / "sample_statement.csv")
    txns = categorise(stmt, load_or_train())
    debit = txns["direction"] == "debit"
    acc = accuracy_score(txns.loc[debit, "true_category"], txns.loc[debit, "category"])
    print(f"Sample statement (debits, n={debit.sum()}) : {acc:.1%}")

    bt = backtest(txns)
    print(bt["rows"].round(0).to_string(index=False))
    print(f"Forecast MAPE (6-month rolling backtest): {bt['mape']:.1f}%  | naive last-month: {bt['naive_mape']:.1f}%")
