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
    for h in hints:  # then substring (short codes like "dr"/"cr" only match exactly)
        if len(h) <= 3:
            continue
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
        raise ValueError(f"Could not find a date and a description column. Columns found: {cols[:12]}")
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
            raise ValueError(f"Could not find amount columns (debit/credit or amount). Columns found: {cols[:12]}")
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
    r"(?P<desc>.+?)\s+(?P<a1>[\d,]+\.\d{1,2})(?:\s+(?P<a2>[\d,]+\.\d{1,2}))?(?:\s+(?P<a3>[\d,]+\.\d{1,2}))?\s*$"
)


CREDIT_WORDS = re.compile(r"\b(CR|SALARY|REFUND|CREDIT|CREDITED|DEPOSIT|INTEREST CREDITED|CASHBACK|PENSION)\b", re.I)
DEBIT_WORDS = re.compile(r"\b(DR|CHARGES?|FEE|WDL|WITHDRAWAL|DEBIT|PURCHASE|POS|EMI|PREMIUM)\b", re.I)


def keyword_direction(desc: str) -> str | None:
    debit, credit = bool(DEBIT_WORDS.search(desc)), bool(CREDIT_WORDS.search(desc))
    if debit != credit:
        return "debit" if debit else "credit"
    return None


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

    # Column order for "debit credit balance" layouts, read from the header line if there is one.
    head = next((ln.lower() for ln in lines if re.search(r"debit|withdrawal|credit|deposit", ln, re.I)
                 and not LINE_RE.match(ln.strip())), "")
    def _at(words):
        hits = [m.start() for w in words for m in [re.search(rf"\b{w}", head)] if m]
        return min(hits) if hits else -1
    d_at, c_at = _at(("debit", "withdrawal", "dr\\b")), _at(("credit", "deposit", "cr\\b"))
    credit_first = 0 <= c_at < d_at

    rows, prev_balance = [], None
    for ln in lines:
        m = LINE_RE.match(ln.strip())
        if not m:
            continue
        nums = [float(x.replace(",", "")) for x in (m["a1"], m["a2"], m["a3"]) if x]
        amount, balance = nums[0], nums[-1] if len(nums) > 1 else None
        column_dir = None
        if len(nums) == 3 and (nums[0] == 0) != (nums[1] == 0):  # separate debit and credit columns
            first = "credit" if credit_first else "debit"
            column_dir = first if nums[0] else ("debit" if first == "credit" else "credit")
            amount = nums[0] or nums[1]
        if column_dir:
            direction = column_dir
        elif balance is not None and prev_balance is not None and abs(prev_balance + amount - balance) < 0.011:
            direction = "credit"
        elif balance is not None and prev_balance is not None and abs(prev_balance - amount - balance) < 0.011:
            direction = "debit"
        else:  # first row, or same-day rows printed out of balance order
            direction = keyword_direction(m["desc"]) or (
                "credit" if balance is not None and prev_balance is not None and balance > prev_balance else "debit")
        prev_balance = balance
        rows.append({"date": m["date"], "description": m["desc"], "amount": amount, "direction": direction})
    if not rows:
        raise ValueError("No transactions found in PDF (is it a scanned image?)")
    df = pd.DataFrame(rows)
    df["date"] = parse_dates(df["date"])
    return df.dropna(subset=["date"]).reset_index(drop=True)


MAX_BYTES = 10 * 1024 * 1024
MAX_ROWS = 50_000
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


class StatementError(ValueError):
    """A problem with the uploaded file, safe to show to the user."""


def _sanitise(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["description"] = (df["description"].astype(str).map(lambda t: CONTROL.sub(" ", t))
                         .str.replace(r"\s+", " ", regex=True).str.strip().str[:300])
    df = df[df["description"].str.len() > 0]
    df = df[df["amount"].between(0.01, 1e9)]
    if df.empty:
        raise StatementError("No valid transactions found (need dates, descriptions and non-zero amounts).")
    return df.reset_index(drop=True)


def read_statement(data: bytes, filename: str) -> pd.DataFrame:
    """Validate an upload (size, type by content, encoding, row count) and parse it."""
    if len(data) == 0:
        raise StatementError("The file is empty.")
    if len(data) > MAX_BYTES:
        raise StatementError("File is larger than 10 MB.")
    name = filename.lower()
    if data[:5] == b"%PDF-":
        if not name.endswith(".pdf"):
            raise StatementError("File content is a PDF but the extension says otherwise.")
        try:
            df = read_pdf(io.BytesIO(data))
        except ValueError as e:
            raise StatementError(str(e)) from None
        except Exception:
            raise StatementError("Could not read this PDF (is it password-protected or scanned?).") from None
    elif name.endswith(".pdf"):
        raise StatementError("This file has a .pdf extension but is not a PDF.")
    else:
        if b"\x00" in data[:4096]:
            raise StatementError("This doesn't look like a text CSV file.")
        text = None
        for enc in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                text = data.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        try:
            raw = pd.read_csv(io.StringIO(text), sep=None, engine="python", dtype=str, nrows=MAX_ROWS + 1)
        except Exception:
            raise StatementError("Could not parse the CSV. Is it comma/semicolon separated with a header row?") from None
        if len(raw) > MAX_ROWS:
            raise StatementError(f"More than {MAX_ROWS:,} rows; please upload a shorter period.")
        try:
            df = normalise(raw)
        except ValueError as e:
            raise StatementError(str(e)) from None
    return _sanitise(df)
