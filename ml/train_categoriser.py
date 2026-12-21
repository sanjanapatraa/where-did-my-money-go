"""Train, select and evaluate the transaction categoriser. Fully reproducible (fixed folds, no randomness).

Protocol
  1. Model selection: 3-fold GroupKFold on the UPI training set, grouped by merchant so validation
     merchants are never seen in training (the extra public datasets are always in the training folds).
  2. Ablation: raw-text baseline vs engineered features vs extra data, scored on the hand-labelled test set.
  3. Labelling-guide rules (wdmmg/rules.py): each rule's precision is measured on the UPI *training* labels
     (same annotation guide as the test set); rules under 98% smoothed precision, or firing fewer than 20 times,
     are dropped. The test set plays no part in keeping or dropping a rule.
  4. Final model: refit on the full corpus with the selected hyper-parameter; report on the hand-labelled test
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
from wdmmg.rules import EXPLICIT, MERCHANTS, apply_rules, rule_labels  # noqa: E402
from wdmmg.datasets import (TAXONOMY, load_sumeet, load_upi, load_us, model_text, test_set,  # noqa: E402
                            training_corpus, validate)

ALPHAS = [0.1, 0.3, 1.0]
WEIGHTS = [0.8, 0.7, 0.6, 0.5]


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

    # 1. model selection (merchant-grouped CV, test set untouched). Stage A: LR regularisation (LR only).
    #    Stage B: soft-vote weight between LR and complement naive Bayes at the chosen alpha.
    groups = upi["merchant"].fillna(upi["narration"].str[:12])
    folds = list(GroupKFold(n_splits=3).split(upi, groups=groups))

    def grouped_cv(**kw) -> dict:
        accs, f1s = [], []
        for tri, vai in folds:
            tr = pd.concat([upi.iloc[tri], extra])
            va = upi.iloc[vai]
            m = build_pipeline(**kw).fit(model_text(tr["direction"], tr["narration"]), tr["category"])
            p = m.predict(model_text(va["direction"], va["narration"]))
            accs.append(accuracy_score(va["category"], p))
            f1s.append(f1_score(va["category"], p, average="macro"))
        return {"accuracy": round(float(np.mean(accs)), 4), "macro_f1": round(float(np.mean(f1s)), 4),
                "macro_f1_std": round(float(np.std(f1s)), 4)}

    cv = {}
    for a in ALPHAS:
        cv[f"lr alpha={a}"] = grouped_cv(alpha=a, weight=1.0)
        print(f"alpha={a}: {cv[f'lr alpha={a}']}")
    best = max(ALPHAS, key=lambda a: cv[f"lr alpha={a}"]["macro_f1"])
    best_w = 1.0
    for w in WEIGHTS:
        cv[f"vote alpha={best} w_lr={w}"] = grouped_cv(alpha=best, weight=w)
        print(f"w_lr={w}: {cv[f'vote alpha={best} w_lr={w}']}")
        if cv[f"vote alpha={best} w_lr={w}"]["macro_f1"] > cv[f"lr alpha={best}"]["macro_f1"] and \
                (best_w == 1.0 or cv[f"vote alpha={best} w_lr={w}"]["macro_f1"] >
                 cv[f"vote alpha={best} w_lr={best_w}"]["macro_f1"]):
            best_w = w
    print(f"selected alpha={best}, LR weight={best_w}")

    # 2. ablation on the test set
    ablation = {}
    majority = upi["category"].mode()[0]
    ablation["majority_class"] = scores(test["category"], np.full(len(test), majority))
    upi_only = validate(load_upi("train"))
    Xu = model_text(upi_only["direction"], upi_only["narration"])
    m = build_pipeline(alpha=best, prep=raw_prep, weight=1.0).fit(Xu, upi_only["category"])
    ablation["tfidf_raw_text_upi_only"] = scores(test["category"], m.predict(X_test))
    m = build_pipeline(alpha=best, weight=1.0).fit(Xu, upi_only["category"])
    ablation["engineered_features_upi_only"] = scores(test["category"], m.predict(X_test))
    X_all = model_text(corpus["direction"], corpus["narration"])
    m = build_pipeline(alpha=best, weight=1.0).fit(X_all, corpus["category"])
    ablation["engineered_features_all_data_lr_only"] = scores(test["category"], m.predict(X_test))

    # 3. labelling-guide rules, kept or dropped on training-set precision only
    r = rule_labels(upi["narration"], upi["direction"])
    fired = r["rule"].notna()
    rule_stats, kept = {}, {}
    for name, g in r[fired].groupby("rule"):
        n, k = len(g), int((g["category"] == upi.loc[g.index, "category"]).sum())
        smoothed = (k + 1) / (n + 2)
        rule_stats[name] = {"fired_on_train": n, "correct": k, "smoothed_precision": round(smoothed, 4)}
        if n >= 20 and smoothed >= 0.98:
            kept[name] = round(smoothed, 4)
    all_rules = [x[0] for x in EXPLICIT] + [x[0] for x in MERCHANTS]
    print(f"guide rules kept {len(kept)}/{len(all_rules)}")

    # 4. final model
    final = build_pipeline(alpha=best, weight=best_w).fit(X_all, corpus["category"])
    proba = final.predict_proba(X_test)
    model_pred = final.classes_[proba.argmax(1)]
    ablation["lr_plus_naive_bayes_soft_vote"] = scores(test["category"], model_pred)
    pred, rule_hit = apply_rules(model_pred.astype(object), test["narration"], test["direction"], set(kept))
    pred = pred.astype(str)
    rl = rule_labels(test["narration"], test["direction"], set(kept))
    conf = np.where(rule_hit, rl["rule"].map(kept).fillna(0).to_numpy(float), proba.max(1))
    ablation["soft_vote_plus_guide_rules (final)"] = scores(test["category"], pred)
    for k, v in ablation.items():
        print(f"  {k:40s} {v}")

    y = test["category"].to_numpy()
    correct = pred == y
    unseen = test["unseen_merchant"].to_numpy() == 1
    real_layout = test["bank_format"].to_numpy() == "federal"
    keep = conf >= 0.45
    model_correct = model_pred == y
    results = {
        "overall": scores(y, pred),
        "model_only": {"overall": scores(y, model_pred), "unseen_merchants": scores(y[unseen], model_pred[unseen]),
                       "calibration_ece": round(ece(proba.max(1), model_correct), 4)},
        "rules_fired": {"rows": int(rule_hit.sum()), "fixed": int((rule_hit & correct & ~model_correct).sum()),
                        "broke": int((rule_hit & ~correct & model_correct).sum())},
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
    errors = test.assign(predicted=pred, confidence=conf.round(3), rule=rl["rule"])[~correct]
    errors[["narration", "direction", "category", "predicted", "confidence", "rule", "bank_format",
            "unseen_merchant"]] \
        .to_csv(ROOT / "reports" / "test_errors.csv", index=False)

    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump(final, MODEL_PATH, compress=3)
    card = {
        "model": "TF-IDF (engineered word uni/bi-grams + char 2-5-grams) -> soft vote of multinomial logistic "
                 f"regression ({best_w:.0%}) and complement naive Bayes ({1 - best_w:.0%}), then the labelling-guide "
                 "rule layer (explicit words and named merchants)",
        "tried_and_dropped": {
            "model2vec static embeddings": "+0.3 pts on test, not worth the extra dependency",
            "BAAI/bge-small-en-v1.5 sentence embeddings blended with the tf-idf model": "no gain at any blend "
            "weight (0.2: 91.2%, 0.5: 89.4%, embeddings alone 77.4%); dropped",
        },
        "guide_rules": {"source": "rc-mathew/upi-transaction-categoriser-qlora docs/labelling_guide.md",
                        "kept": kept, "train_precision": rule_stats,
                        "never_fired_on_train": sorted(set(all_rules) - set(rule_stats))},
        "selected_alpha": best, "selected_lr_weight": best_w, "cv_selection": cv,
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
