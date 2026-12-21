"""Transaction categoriser: engineered tokens -> TF-IDF (word + char n-grams) -> logistic regression.

Trained by `ml/train_categoriser.py` on the public datasets in data/raw; the fitted model ships as
models/categoriser.joblib together with models/categoriser_card.json (metrics + provenance).
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import re

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import FeatureUnion, Pipeline

from .datasets import model_text
from .rules import rule_labels
from .textprep import normalise

MODEL_DIR = Path(__file__).resolve().parent.parent / "models"
MODEL_PATH = MODEL_DIR / "categoriser.joblib"
CARD_PATH = MODEL_DIR / "categoriser_card.json"
LOW_CONFIDENCE = 0.45


class SoftVote(BaseEstimator, ClassifierMixin):
    """Weighted soft vote of logistic regression and complement naive Bayes on the same tf-idf features.

    LR is the stronger, well-calibrated model; CNB generalises better to unseen merchants. `weight` is the
    LR share and is chosen by merchant-grouped cross-validation (ml/train_categoriser.py).
    """

    def __init__(self, alpha: float = 0.3, nb_alpha: float = 0.1, weight: float = 0.7):
        self.alpha, self.nb_alpha, self.weight = alpha, nb_alpha, weight

    def fit(self, X, y):
        self.lr_ = LogisticRegression(alpha=self.alpha, max_iter=3000).fit(X, y)
        self.nb_ = ComplementNB(alpha=self.nb_alpha).fit(X, y) if self.weight < 1 else None
        self.classes_ = self.lr_.classes_
        return self

    def predict_proba(self, X):
        p = self.lr_.predict_proba(X)
        if self.nb_ is not None:
            p = self.weight * p + (1 - self.weight) * self.nb_.predict_proba(X)
        return p

    def predict(self, X):
        return self.classes_[self.predict_proba(X).argmax(1)]

    @property
    def coef_(self):  # used for explanations (the LR component)
        return self.lr_.coef_


def build_pipeline(alpha: float = 0.3, char_features: int = 100_000, prep=normalise, weight: float = 0.7,
                   nb_alpha: float = 0.1) -> Pipeline:
    token = r"\S+"
    features = FeatureUnion([
        ("word", TfidfVectorizer(preprocessor=prep, token_pattern=token, ngram_range=(1, 2),
                                 sublinear_tf=True, min_df=2, dtype=np.float32)),
        ("char", TfidfVectorizer(preprocessor=prep, analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True,
                                 min_df=2, max_features=char_features, dtype=np.float32)),
    ])
    return Pipeline([("features", features), ("clf", SoftVote(alpha=alpha, nb_alpha=nb_alpha, weight=weight))])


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
# IFSC bank prefixes that trail UPI narrations: hidden from display names only, so merchant keys stay stable
BANK_CODES = {"icic", "hdfc", "sbin", "pytm", "barb", "punb", "cnrb", "ubin", "idib", "ioba", "indb", "fdrl", "idfb"}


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
    words = [w for w in _words(description) if w not in BANK_CODES]
    if not words:  # e.g. "H AND M*APP": every token was filtered, so fall back to the letters themselves
        words = re.findall(r"[A-Za-z][A-Za-z&]*", re.sub(r"\d+", " ", description))[:3]
    return " ".join(words[:3]).upper()[:32] or "UNKNOWN"


def guide_rules() -> dict[str, float]:
    """Labelling-guide rules that passed the training-precision check, with their smoothed precision."""
    return model_card().get("guide_rules", {}).get("kept", {})


def categorise(df: pd.DataFrame, model: Pipeline, corrections: dict[str, str] | None = None,
               consistent: bool = True, rules: dict[str, float] | None = None) -> pd.DataFrame:
    """Add category, confidence, runner-up class and the source of the label (model, guide rule or your rule).

    Order of precedence: your corrections > labelling-guide rules > model. `rules` defaults to the rules kept in
    the model card; pass {} to see the model alone.
    """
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
    rules = guide_rules() if rules is None else rules
    if rules and len(out):
        r = rule_labels(out["description"], out["direction"], set(rules))
        fired = r["category"].notna()
        changed = fired & (r["category"] != out["category"])
        out.loc[changed, "alt_category"] = out.loc[changed, "category"]
        out.loc[changed, "alt_confidence"] = out.loc[changed, "confidence"]
        out.loc[fired, "category"] = r.loc[fired, "category"]
        out.loc[fired, "confidence"] = r.loc[fired, "rule"].map(rules).round(3)
        out.loc[fired, "label_source"] = "guide rule"
    if corrections:
        hit = key.isin(corrections.keys())
        out.loc[hit, "category"] = key[hit].map(corrections)
        out.loc[hit, "confidence"] = 1.0
        out.loc[hit, "label_source"] = "your rule"
    return out


def explain(model: Pipeline, description: str, direction: str, top: int = 8) -> tuple[str, pd.DataFrame]:
    """Tokens that pushed this narration towards its predicted class: tf-idf value x class coefficient."""
    feats: FeatureUnion = model.named_steps["features"]
    clf: SoftVote = model.named_steps["clf"]
    x = feats.transform(model_text(pd.Series([direction]), pd.Series([description]))).tocsr()
    k = int(np.argmax(clf.predict_proba(x)[0]))
    names = []
    for nm, t in feats.transformer_list:
        if nm == "word":
            names.extend(f"word: {n}" for n in t.get_feature_names_out())
        else:  # make the word boundaries inside character n-grams visible
            names.extend(f"chars: “{n.replace(' ', '␣')}”" for n in t.get_feature_names_out())
    names = np.asarray(names)
    contrib = x.multiply(clf.coef_[k]).tocsr()
    order = np.argsort(-contrib.data)[:top]
    table = pd.DataFrame({"feature": names[contrib.indices[order]], "push": contrib.data[order].round(3)})
    return str(clf.classes_[k]), table
