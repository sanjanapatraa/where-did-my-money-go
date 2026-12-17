"""Train and backtest the global spend forecaster on real Berka (PKDD'99) bank accounts.

Protocol: train on all target months up to 1997-12; test on every account-month in 1998 (12 months x
up to 4,500 accounts), so each forecast only uses history available at the time. Compared with naive
(last month), seasonal naive (same month last year) and 3-month moving average.

Metrics (per forecast, then aggregated): WAPE, median APE, sMAPE, MASE (scaled by each account's in-sample
naive MAE) and 80% interval coverage.

Outputs: models/forecaster.joblib, models/forecaster_card.json, reports/forecast_backtest_sample.csv
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import joblib  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import sklearn  # noqa: E402
from sklearn.ensemble import HistGradientBoostingRegressor  # noqa: E402
from sklearn.linear_model import Ridge  # noqa: E402

from wdmmg.forecast import FEATURES, MODEL_PATH, training_frame  # noqa: E402

SPLIT = "1997-12"


def metrics(actual: np.ndarray, pred: np.ndarray, mase_scale: np.ndarray) -> dict:
    err = np.abs(actual - pred)
    pos = actual > 0
    return {
        "WAPE_%": round(float(err.sum() / actual.sum() * 100), 2),
        "median_APE_%": round(float(np.median(err[pos] / actual[pos]) * 100), 2),
        "sMAPE_%": round(float(np.mean(2 * err / (np.abs(actual) + np.abs(pred) + 1e-9)) * 100), 2),
        "MASE": round(float(np.mean(err / mase_scale)), 3),
    }


def main():
    t0 = time.time()
    monthly = pd.read_parquet(ROOT / "data" / "processed" / "berka_monthly.parquet")
    # The first month of each account is partial (opened mid-month): drop it.
    first = monthly.groupby("account_id")["month"].transform("min")
    monthly = monthly[monthly["month"] != first]
    frame = training_frame(monthly)
    # MASE denominator: in-sample mean |y_t - y_{t-1}| per account, using only pre-1998 data.
    pre = monthly[monthly["month"] <= SPLIT].sort_values(["account_id", "month"])
    scale = pre.groupby("account_id")["outflow"].apply(lambda s: s.diff().abs().mean()).rename("mase_scale")
    frame = frame.merge(scale, left_on="account_id", right_index=True, how="left")
    train = frame[frame["month"] <= SPLIT]
    test = frame[(frame["month"] > SPLIT) & frame["mase_scale"].gt(0)]
    print(f"train rows {len(train):,} | test rows {len(test):,} ({test['account_id'].nunique():,} accounts)")

    Xtr, ytr = train[FEATURES], train["y"]
    point = HistGradientBoostingRegressor(loss="absolute_error", max_iter=400, learning_rate=0.05, max_leaf_nodes=31,
                                          min_samples_leaf=100, l2_regularization=1.0, random_state=0)
    point.fit(Xtr, ytr)
    q10 = HistGradientBoostingRegressor(loss="quantile", quantile=0.1, max_iter=300, learning_rate=0.05,
                                        min_samples_leaf=100, random_state=0).fit(Xtr, ytr)
    q90 = HistGradientBoostingRegressor(loss="quantile", quantile=0.9, max_iter=300, learning_rate=0.05,
                                        min_samples_leaf=100, random_state=0).fit(Xtr, ytr)
    ridge_feats = ["lag1", "lag2", "lag3", "mean3", "mean6", "std6", "trend6"]
    ridge = Ridge(alpha=1.0).fit(train[ridge_feats], ytr)

    actual = test["actual"].to_numpy()
    s = test["scale"].to_numpy()
    preds = {
        "naive_last_month": test["naive"].to_numpy(),
        "seasonal_naive": test["snaive"].fillna(test["naive"]).to_numpy(),
        "moving_avg_3": test["ma3"].to_numpy(),
        "median_6": test["median6"].to_numpy(),
        "ridge_global": np.clip(ridge.predict(test[ridge_feats]), 0, None) * s,
        "hist_gbm_global": np.clip(point.predict(test[FEATURES]), 0, None) * s,
    }
    mase_scale = test["mase_scale"].to_numpy()
    results = {k: metrics(actual, v, mase_scale) for k, v in preds.items()}
    lo = np.minimum(q10.predict(test[FEATURES]), q90.predict(test[FEATURES])) * s
    hi = np.maximum(q10.predict(test[FEATURES]), q90.predict(test[FEATURES])) * s
    coverage = float(((actual >= lo) & (actual <= hi)).mean())
    for k, v in results.items():
        print(f"  {k:18s} {v}")
    print(f"  80% interval coverage: {coverage:.3f}")

    # Ablation-free importance proxy: drop in WAPE when a feature is permuted.
    rng = np.random.default_rng(0)
    base = results["hist_gbm_global"]["WAPE_%"]
    importance = {}
    for f in FEATURES:
        Xp = test[FEATURES].copy()
        Xp[f] = rng.permutation(Xp[f].to_numpy())
        importance[f] = round(metrics(actual, np.clip(point.predict(Xp), 0, None) * s, mase_scale)["WAPE_%"] - base, 2)

    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump({"point": point, "q10": q10, "q90": q90}, MODEL_PATH, compress=3)
    card = {
        "data": "Berka PKDD'99 Czech bank, monthly outflow (debits + withdrawals) per account, 1993-1998",
        "accounts": int(monthly["account_id"].nunique()), "account_months": int(len(monthly)),
        "train_rows": int(len(train)), "test_rows": int(len(test)), "test_period": "1998-01..1998-12",
        "model": "HistGradientBoostingRegressor (absolute-error loss) on scale-free lag features, global across accounts",
        "features": FEATURES, "results": results, "interval_80_coverage": round(coverage, 4),
        "permutation_importance_wape_increase": dict(sorted(importance.items(), key=lambda kv: -kv[1])),
        "sklearn_version": sklearn.__version__, "train_seconds": round(time.time() - t0, 1),
    }
    (MODEL_PATH.parent / "forecaster_card.json").write_text(json.dumps(card, indent=2))
    sample = test.assign(forecast=preds["hist_gbm_global"], low=lo, high=hi)
    top_accounts = sample["account_id"].value_counts().index[:40]
    sample[sample["account_id"].isin(top_accounts)][["account_id", "month", "actual", "forecast", "low", "high",
                                                      "naive"]].round(2).to_csv(
        ROOT / "reports" / "forecast_backtest_sample.csv", index=False)
    print(f"saved {MODEL_PATH} ({MODEL_PATH.stat().st_size / 1e6:.1f} MB) in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
