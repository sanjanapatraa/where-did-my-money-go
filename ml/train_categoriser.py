"""Train, select and evaluate the transaction categoriser. Fully reproducible (fixed folds, no randomness).

Protocol
  1. Model selection: 3-fold GroupKFold on the UPI training set, grouped by merchant so validation
     merchants are never seen in training (the extra public datasets are always in the training folds).
  2. Ablation: raw-text baseline vs engineered features vs extra data, scored on the hand-labelled test set.
  3. Final model: refit on the full corpus with the selected hyper-parameter; report on the hand-labelled test
     set (217 rows, never used for fitting or selection) overall, by seen/unseen merchant and by bank layout.

Outputs: models/categoriser.joblib, models/categoriser_card.json, reports/confusion_matrix.csv
"""
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import joblib  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import sklearn  # noqa: E402
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score  # noqa: E402
from sklearn.model_selection import GroupKFold  # noqa: E402

from wdmmg.categoriser import CARD_PATH, MODEL_PATH, build_pipeline  # noqa: E402
from wdmmg.datasets import (TAXONOMY, load_sumeet, load_upi, load_us, model_text, test_set,  # noqa: E402
                            training_corpus, validate)

ALPHAS = [0.1, 0.3, 1.0]


def raw_prep(text: str) -> str:
    """Baseline preprocessing: lowercase, digits removed. No domain features."""
    return re.sub(r"\d+", " ", text.lower())


def scores(y, p) -> dict:
    return {"accuracy": round(float(accuracy_score(y, p)), 4),
            "macro_f1": round(float(f1_score(y, p, average="macro")), 4),
            "weighted_f1": round(float(f1_score(y, p, average="weighted")), 4), "n": int(len(y))}


def ece(conf: np.ndarray, correct: np.ndarray, bins: int = 10) -> float:
    edges = np.linspace(0, 1, bins + 1)
    total = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            total += m.mean() * abs(conf[m].mean() - correct[m].mean())
    return float(total)


def main():
    t0 = time.time()
    upi = validate(load_upi("train"))
    extra = validate(pd.concat([load_us(), load_sumeet()], ignore_index=True))
    corpus = training_corpus()
    test = test_set()
    X_test = model_text(test["direction"], test["narration"])
    print(f"corpus {len(corpus):,} rows ({corpus['source'].value_counts().to_dict()}), test {len(test)} rows")

    # 1. model selection (merchant-grouped CV, test set untouched)
    groups = upi["merchant"].fillna(upi["narration"].str[:12])
    cv = {}
    for a in ALPHAS:
        accs, f1s = [], []
        for tri, vai in GroupKFold(n_splits=3).split(upi, groups=groups):
            tr = pd.concat([upi.iloc[tri], extra])
            va = upi.iloc[vai]
            m = build_pipeline(alpha=a).fit(model_text(tr["direction"], tr["narration"]), tr["category"])
            p = m.predict(model_text(va["direction"], va["narration"]))
            accs.append(accuracy_score(va["category"], p))
            f1s.append(f1_score(va["category"], p, average="macro"))
        cv[a] = {"accuracy": round(float(np.mean(accs)), 4), "macro_f1": round(float(np.mean(f1s)), 4),
                 "macro_f1_std": round(float(np.std(f1s)), 4)}
        print(f"alpha={a}: grouped-CV {cv[a]}")
    best = max(cv, key=lambda a: cv[a]["macro_f1"])
    print(f"selected alpha={best}")

    # 2. ablation on the test set
    ablation = {}
    majority = upi["category"].mode()[0]
    ablation["majority_class"] = scores(test["category"], np.full(len(test), majority))
    upi_only = validate(load_upi("train"))
    Xu = model_text(upi_only["direction"], upi_only["narration"])
    m = build_pipeline(alpha=best, prep=raw_prep).fit(Xu, upi_only["category"])
    ablation["tfidf_raw_text_upi_only"] = scores(test["category"], m.predict(X_test))
    m = build_pipeline(alpha=best).fit(Xu, upi_only["category"])
    ablation["engineered_features_upi_only"] = scores(test["category"], m.predict(X_test))

    # 3. final model
    final = build_pipeline(alpha=best).fit(model_text(corpus["direction"], corpus["narration"]), corpus["category"])
    proba = final.predict_proba(X_test)
    pred = final.classes_[proba.argmax(1)]
    conf = proba.max(1)
    ablation["engineered_features_all_data (final)"] = scores(test["category"], pred)
    for k, v in ablation.items():
        print(f"  {k:40s} {v}")

    y = test["category"].to_numpy()
    correct = pred == y
    unseen = test["unseen_merchant"].to_numpy() == 1
    real_layout = test["bank_format"].to_numpy() == "federal"
    keep = conf >= 0.45
    results = {
        "overall": scores(y, pred),
        "seen_merchants": scores(y[~unseen], pred[~unseen]),
        "unseen_merchants": scores(y[unseen], pred[unseen]),
        "real_statement_layout": scores(y[real_layout], pred[real_layout]),
        "calibration_ece": round(ece(conf, correct), 4),
        "confidence_ge_0.45": {"coverage": round(float(keep.mean()), 4),
                               "accuracy": round(float(correct[keep].mean()), 4)},
    }
    print(json.dumps(results, indent=1))
    report = classification_report(y, pred, output_dict=True, zero_division=0)
    per_class = {c: {k: round(v, 3) for k, v in report[c].items()} for c in TAXONOMY if c in report}

    labels = [c for c in TAXONOMY if c in set(y) | set(pred)]
    cm = pd.DataFrame(confusion_matrix(y, pred, labels=labels), index=labels, columns=labels)
    (ROOT / "reports").mkdir(exist_ok=True)
    cm.to_csv(ROOT / "reports" / "confusion_matrix.csv")
    errors = test.assign(predicted=pred, confidence=conf.round(3))[~correct]
    errors[["narration", "direction", "category", "predicted", "confidence", "bank_format", "unseen_merchant"]] \
        .to_csv(ROOT / "reports" / "test_errors.csv", index=False)

    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump(final, MODEL_PATH, compress=3)
    card = {
        "model": "TF-IDF (engineered word uni/bi-grams + char 2-5-grams) -> multinomial logistic regression",
        "selected_alpha": best, "cv_selection": {str(k): v for k, v in cv.items()},
        "training_rows": int(len(corpus)), "training_sources": corpus["source"].value_counts().to_dict(),
        "test_set": "rc-mathew/upi-transaction-narrations-synthetic test.csv (hand-labelled, 217 rows)",
        "ablation_on_test": ablation, "test_results": results, "per_class": per_class,
        "classes": list(final.classes_), "sklearn_version": sklearn.__version__,
        "train_seconds": round(time.time() - t0, 1),
    }
    CARD_PATH.write_text(json.dumps(card, indent=2))
    print(f"saved {MODEL_PATH} ({MODEL_PATH.stat().st_size / 1e6:.1f} MB) in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
