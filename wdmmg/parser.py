"""Parse bank statements (CSV or PDF) into one standard frame.

Output columns: date (datetime64), description (str), amount (float, positive = money out),
direction ("debit" | "credit").
"""
from __future__ import annotations

import io
import re

import pandas as pd

DATE_HINTS = ["date", "txn date", "transaction date", "value date", "posting date", "tran date"]
DESC_HINTS = ["description", "narration", "particulars", "details", "remarks", "transaction details"]
DEBIT_HINTS = ["debit", "withdrawal", "withdrawal amt", "dr", "debit amount", "withdrawals"]
CREDIT_HINTS = ["credit", "deposit", "deposit amt", "cr", "credit amount", "deposits"]
AMOUNT_HINTS = ["amount", "txn amount", "transaction amount", "amount (inr)"]


def _find(cols: list[str], hints: list[str]) -> str | None:
    norm = {c: re.sub(r"[^a-z ]", "", c.lower()).strip() for c in cols}
    for h in hints:  # exact match first
        for c, n in norm.items():
            if n == h:
                return c
    for h in hints:  # then substring
        for c, n in norm.items():
            if h in n:
                return c
    return None


def _to_num(s: pd.Series) -> pd.Series:
    cleaned = (s.astype(str).str.replace(r"[₹,\s]|INR|Rs\.?", "", regex=True)
               .str.replace(r"\(([\d.]+)\)", r"-\1", regex=True)
               .replace({"": None, "nan": None, "None": None, "-": None}))
    return pd.to_numeric(cleaned, errors="coerce")


def parse_dates(s: pd.Series) -> pd.Series:
    """ISO dates parse as-is; anything else is read day-first (Indian banks use dd/mm/yyyy)."""
    s = s.astype(str).str.strip()
    if s.str.match(r"^\d{4}-\d{2}-\d{2}").all():
        return pd.to_datetime(s.str[:10], format="%Y-%m-%d", errors="coerce")
    return pd.to_datetime(s, errors="coerce", dayfirst=True, format="mixed")


def normalise(raw: pd.DataFrame) -> pd.DataFrame:
    """Map a bank-specific table onto the standard columns."""
    raw = raw.copy()
    raw.columns = [str(c).strip() for c in raw.columns]
    cols = list(raw.columns)
    dcol, desc = _find(cols, DATE_HINTS), _find(cols, DESC_HINTS)
    if dcol is None or desc is None:
        raise ValueError(f"Could not find date/description columns in {cols}")
    debit, credit = _find(cols, DEBIT_HINTS), _find(cols, CREDIT_HINTS)
    out = pd.DataFrame({
        "date": parse_dates(raw[dcol]),
        "description": raw[desc].astype(str).str.strip(),
    })
    if debit and credit and debit != credit:
        dr, cr = _to_num(raw[debit]).fillna(0), _to_num(raw[credit]).fillna(0)
        out["amount"] = (dr - cr).abs()
        out["direction"] = (dr > 0).map({True: "debit", False: "credit"})
    else:
        acol = _find(cols, AMOUNT_HINTS)
        if acol is None:
            raise ValueError(f"Could not find amount columns in {cols}")
        amt = _to_num(raw[acol])
        type_col = _find(cols, ["type", "dr/cr", "drcr", "cr/dr"])
        if type_col is not None:
            is_debit = raw[type_col].astype(str).str.upper().str.startswith("D")
        else:
            is_debit = amt < 0  # signed amounts: negative = spend
        out["amount"] = amt.abs()
        out["direction"] = is_debit.map({True: "debit", False: "credit"})
    if "true_category" in raw.columns:  # synthetic data keeps its label for evaluation
        out["true_category"] = raw["true_category"].values
    out = out.dropna(subset=["date", "amount"])
    out = out[out["amount"] > 0]
    return out.sort_values("date", kind="stable").reset_index(drop=True)


def read_csv(file) -> pd.DataFrame:
    return normalise(pd.read_csv(file))


LINE_RE = re.compile(
    r"^(?P<date>\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2} \w{3} \d{2,4})\s+"
    r"(?P<desc>.+?)\s+(?P<a1>[\d,]+\.\d{2})(?:\s+(?P<a2>[\d,]+\.\d{2}))?(?:\s+(?P<a3>[\d,]+\.\d{2}))?\s*$"
)


def read_pdf(file) -> pd.DataFrame:
    """Extract transactions from a text-based PDF statement.

    Tries pdfplumber's table extraction first; falls back to line-by-line regex.
    Scanned (image-only) PDFs are not supported.
    """
    import pdfplumber

    data = file.read() if hasattr(file, "read") else open(file, "rb").read()
    tables, lines = [], []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            for t in page.extract_tables() or []:
                if t and len(t) > 1:
                    tables.append(t)
            lines.extend((page.extract_text() or "").splitlines())

    if tables:
        header = [str(h or "").strip() for h in tables[0][0]]
        body = [r for t in tables for r in (t[1:] if [str(h or "").strip() for h in t[0]] == header else t)]
        try:
            return normalise(pd.DataFrame(body, columns=header))
        except ValueError:
            pass

    rows, prev_balance = [], None
    for ln in lines:
        m = LINE_RE.match(ln.strip())
        if not m:
            continue
        nums = [float(x.replace(",", "")) for x in (m["a1"], m["a2"], m["a3"]) if x]
        amount, balance = nums[0], nums[-1] if len(nums) > 1 else None
        if balance is not None and prev_balance is not None:
            direction = "credit" if balance > prev_balance else "debit"
        else:
            direction = "credit" if re.search(r"\b(CR|SALARY|REFUND|CREDIT)\b", m["desc"], re.I) else "debit"
        prev_balance = balance
        rows.append({"date": m["date"], "description": m["desc"], "amount": amount, "direction": direction})
    if not rows:
        raise ValueError("No transactions found in PDF (is it a scanned image?)")
    df = pd.DataFrame(rows)
    df["date"] = parse_dates(df["date"])
    return df.dropna(subset=["date"]).reset_index(drop=True)


def read_statement(file, filename: str) -> pd.DataFrame:
    if filename.lower().endswith(".pdf"):
        return read_pdf(file)
    return read_csv(file)
