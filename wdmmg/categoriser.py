"""Merchant-name text classifier: TF-IDF (word + character n-grams) -> logistic regression."""
from __future__ import annotations

import re
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import GroupShuffleSplit, train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer

from .synth import labelled_descriptions

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "categoriser.joblib"

NOISE = re.compile(
    r"\b(UPI|POS|ACH|NEFT|IMPS|RTGS|BIL|ONL|DR|CR|PAYMENT|PAYMENTS|PVT|LTD|INDIA|IN|ORDER|ONLINE|APP|STORE|"
    r"HDFC|ICIC|SBIN|AXIS|KKBK|YESB|PYTM|UTIB|YBL|OKAXIS|PAYTM|OKHDFCBANK|OKSBI|IBL|AXL|"
    r"BANGALORE|MUMBAI|DELHI|PUNE|HYDERABAD|CHENNAI|KOLKATA|BHUBANESWAR)\b"
)


def clean(text: str) -> str:
    """Strip reference numbers, bank codes and city names, keeping the merchant words."""
    t = str(text).upper()
    t = re.sub(r"[A-Z]{4}0\d{6}", " ", t)          # IFSC codes
    t = re.sub(r"\d+", " ", t)                       # refs, card numbers
    t = re.sub(r"[^A-Z ]", " ", t)
    t = NOISE.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip().lower()


def build_pipeline() -> Pipeline:
    features = FeatureUnion([
        ("word", TfidfVectorizer(preprocessor=clean, ngram_range=(1, 2), sublinear_tf=True)),
        ("char", TfidfVectorizer(preprocessor=clean, analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)),
    ])
    return Pipeline([("features", features),
                     ("clf", LogisticRegression(alpha=1 / 8.0, max_iter=2000, class_weight="balanced"))])


def train(df: pd.DataFrame | None = None, save: bool = True) -> Pipeline:
    df = labelled_descriptions() if df is None else df
    model = build_pipeline().fit(df["description"], df["category"])
    if save:
        MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(model, MODEL_PATH)
    return model


def load_or_train() -> Pipeline:
    if MODEL_PATH.exists():
        try:
            return joblib.load(MODEL_PATH)
        except Exception:  # version mismatch on a new host: retrain (takes ~2s)
            pass
    return train()


def evaluate(seed: int = 0) -> dict:
    """Two honest numbers: accuracy on new descriptions of known merchants, and on merchants never seen."""
    df = labelled_descriptions()
    tr, te = train_test_split(df, test_size=0.25, random_state=seed, stratify=df["category"])
    m = build_pipeline().fit(tr["description"], tr["category"])
    seen_acc = accuracy_score(te["category"], m.predict(te["description"]))

    gss = GroupShuffleSplit(n_splits=5, test_size=0.2, random_state=seed)
    unseen = []
    for tri, tei in gss.split(df, groups=df["merchant"]):
        mm = build_pipeline().fit(df.iloc[tri]["description"], df.iloc[tri]["category"])
        unseen.append(accuracy_score(df.iloc[tei]["category"], mm.predict(df.iloc[tei]["description"])))
    return {
        "seen_merchant_accuracy": float(seen_acc),
        "unseen_merchant_accuracy": float(np.mean(unseen)),
        "report": classification_report(te["category"], m.predict(te["description"]), zero_division=0),
    }


def categorise(df: pd.DataFrame, model: Pipeline | None = None) -> pd.DataFrame:
    """Add category + confidence. Credits are labelled Income without calling the model."""
    model = model or load_or_train()
    out = df.copy()
    proba = model.predict_proba(out["description"])
    out["category"] = model.classes_[proba.argmax(1)]
    out["confidence"] = proba.max(1).round(3)
    out["merchant"] = out["description"].map(lambda d: clean(d).upper()[:28] or "UNKNOWN")
    credit = out["direction"] == "credit"
    out.loc[credit, "category"] = "Income"
    out.loc[credit, "confidence"] = 1.0
    return out
