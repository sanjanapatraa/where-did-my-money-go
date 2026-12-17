"""Transaction categoriser: engineered tokens -> TF-IDF (word + char n-grams) -> logistic regression.

Trained by `ml/train_categoriser.py` on the public datasets in data/raw; the fitted model ships as
models/categoriser.joblib together with models/categoriser_card.json (metrics + provenance).
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from .datasets import model_text
from .textprep import normalise

MODEL_DIR = Path(__file__).resolve().parent.parent / "models"
MODEL_PATH = MODEL_DIR / "categoriser.joblib"
CARD_PATH = MODEL_DIR / "categoriser_card.json"
LOW_CONFIDENCE = 0.45


def build_pipeline(alpha: float = 0.3, char_features: int = 100_000, prep=normalise) -> Pipeline:
    token = r"\S+"
    features = FeatureUnion([
        ("word", TfidfVectorizer(preprocessor=prep, token_pattern=token, ngram_range=(1, 2),
                                 sublinear_tf=True, min_df=2, dtype=np.float32)),
        ("char", TfidfVectorizer(preprocessor=prep, analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True,
                                 min_df=2, max_features=char_features, dtype=np.float32)),
    ])
    return Pipeline([("features", features), ("clf", LogisticRegression(alpha=alpha, max_iter=3000))])


def load_model() -> Pipeline:
    if not MODEL_PATH.exists():
        raise FileNotFoundError("models/categoriser.joblib missing: run `python ml/train_categoriser.py`")
    return joblib.load(MODEL_PATH)


def model_card() -> dict:
    return json.loads(CARD_PATH.read_text()) if CARD_PATH.exists() else {}


STOP = {"upi", "upiout", "in", "pos", "to", "dr", "cr", "paid", "via", "payment", "from", "phone", "ybl", "axl",
        "okaxis", "okicici", "oksbi", "okhdfcbank", "ibl", "paytm", "ptys", "bank", "hdfc", "icici", "sbi",
        "axis", "kotak", "yesb", "utib", "kkbk", "pvt", "ltd", "india", "ecm", "ach", "nach", "neft", "imps",
        "cardno", "rzp", "payu", "razorpay", "hdfcbank", "icicibank", "axisbank", "transfer", "p", "m", "fo",
        "pai", "sen", "na", "bil", "onl", "pcd", "ecom", "pur", "d", "the", "of", "and", "for", "online",
        "order", "store", "app", "payments", "services", "limited", "llp", "inc", "co"}


CITIES = {"bangalore", "bengaluru", "blr", "mumbai", "delhi", "new", "pune", "hyderabad", "chennai", "kolkata",
          "bhubaneswar", "noida", "gurgaon", "gurugram", "ahmedabad", "jaipur", "kochi", "mysore", "lucknow"}


def _words(description: str) -> list[str]:
    toks = [t for t in normalise(description).split() if not t.startswith(("dir_", "ch_", "mcc"))]
    words: list[str] = []
    for t in toks:
        if t in STOP or t in CITIES or len(t) < 2:
            continue
        joined = "".join(words)
        if t in words or (joined and (joined.startswith(t) or t.startswith(joined))):
            continue  # "ACT FIBERNET ACTFIBERNE" -> the compacted repeat adds nothing
        words.append(t)
    return words


def merchant_key(description: str) -> str:
    """Stable merchant key: first two meaningful words, spaces removed ("BESCOM ELECTRICITY" == "BESCOMELECTRICITY")."""
    return "".join(_words(description)[:2]) or "unknown"


def display_merchant(description: str) -> str:
    return " ".join(_words(description)[:3]).upper()[:32] or "UNKNOWN"


def categorise(df: pd.DataFrame, model: Pipeline, corrections: dict[str, str] | None = None,
               consistent: bool = True) -> pd.DataFrame:
    """Add category, confidence, runner-up class and the source of the label (model or user rule)."""
    out = df.copy()
    proba = model.predict_proba(model_text(out["direction"], out["description"]))
    classes = model.classes_
    key = out["description"].map(merchant_key)
    if consistent and len(out):
        # Merchant-level consistency: every transaction of one merchant (same direction) gets the label that
        # maximises the merchant's average class probability, so "CULT FIT" can't be Food one month and
        # Shopping the next. Unknown keys are left per-transaction.
        groups = (key + "|" + out["direction"]).to_numpy()
        pdf = pd.DataFrame(proba)
        mean = pdf.groupby(groups).transform("mean").to_numpy()
        known = (key != "unknown").to_numpy()
        proba = np.where(known[:, None], mean, proba)
    order = np.argsort(-proba, axis=1)
    rows = np.arange(len(out))
    out["category"] = classes[order[:, 0]]
    out["confidence"] = proba[rows, order[:, 0]].round(3)
    out["alt_category"] = classes[order[:, 1]]
    out["alt_confidence"] = proba[rows, order[:, 1]].round(3)
    shown = out["description"].map(display_merchant)
    canonical = shown.groupby(key).agg(lambda s: s.value_counts().index[0])  # most common spelling per merchant
    out["merchant_key"] = key
    out["merchant"] = key.map(canonical)
    out["label_source"] = "model"
    if corrections:
        hit = key.isin(corrections.keys())
        out.loc[hit, "category"] = key[hit].map(corrections)
        out.loc[hit, "confidence"] = 1.0
        out.loc[hit, "label_source"] = "your rule"
    return out


def explain(model: Pipeline, description: str, direction: str, top: int = 8) -> tuple[str, pd.DataFrame]:
    """Tokens that pushed this narration towards its predicted class: tf-idf value x class coefficient."""
    feats: FeatureUnion = model.named_steps["features"]
    clf: LogisticRegression = model.named_steps["clf"]
    x = feats.transform(model_text(pd.Series([direction]), pd.Series([description]))).tocsr()
    k = int(np.argmax(clf.predict_proba(x)[0]))
    names = []
    for nm, t in feats.transformer_list:
        prefix = "token" if nm == "word" else "chars"
        names.extend(f"{prefix}: {n}" for n in t.get_feature_names_out())
    names = np.asarray(names)
    contrib = x.multiply(clf.coef_[k]).tocsr()
    order = np.argsort(-contrib.data)[:top]
    table = pd.DataFrame({"feature": names[contrib.indices[order]], "push": contrib.data[order].round(3)})
    return str(clf.classes_[k]), table
