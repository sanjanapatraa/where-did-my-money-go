"""Feature engineering for bank narrations.

Raw narrations mix merchant names with reference numbers, UPI handles, IFSC codes, masked card numbers
and, in some Indian bank layouts, a trailing 4-digit Merchant Category Code (MCC, ISO 18245).
`normalise()` turns one narration into a token string a linear model can learn from:

    "[debit] UPIOUT/618204417735/q512093847@ybl/Paid via /5814"
 -> "dir_debit ch_upiout upiout q ybl paid via mcc_5814 mccg_food"
"""
from __future__ import annotations

import re

# ISO 18245 merchant category code ranges -> coarse group token. Mapping follows the published
# MCC groups (Visa/Mastercard MCC lists); it is domain knowledge, not fitted to any label.
MCC_GROUPS: list[tuple[int, int, str]] = [
    (3000, 3350, "travel"), (3351, 3500, "travel"), (3501, 3999, "travel"),   # airlines, car rental, hotels
    (4011, 4131, "transport"), (4214, 4215, "transport"), (4411, 4582, "travel"), (4722, 4723, "travel"),
    (4784, 4789, "transport"), (4812, 4816, "telecom"), (4821, 4821, "telecom"), (4829, 4829, "transfer"),
    (4899, 4899, "telecom"), (4900, 4900, "utility"),
    (5200, 5299, "shop"), (5300, 5399, "shop"), (5411, 5411, "grocery"), (5422, 5422, "grocery"),
    (5441, 5451, "grocery"), (5462, 5462, "food"), (5499, 5499, "grocery"), (5511, 5599, "transport"),
    (5541, 5542, "fuel"), (5600, 5699, "shop"), (5700, 5799, "shop"), (5811, 5814, "food"),
    (5815, 5818, "digital"), (5912, 5912, "health"), (5900, 5999, "shop"), (6010, 6011, "cash"),
    (6012, 6012, "finance"), (6051, 6051, "finance"), (6211, 6211, "invest"), (6300, 6399, "insurance"),
    (6513, 6513, "rent"), (7011, 7012, "travel"), (7210, 7299, "personal"), (7311, 7399, "business"),
    (7512, 7519, "transport"), (7523, 7523, "transport"), (7832, 7841, "entertainment"),
    (7911, 7999, "entertainment"), (8011, 8099, "health"), (8211, 8299, "education"),
    (9211, 9399, "government"),
]

IFSC = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b", re.I)
MASKED_CARD = re.compile(r"\b\d{4,6}X{4,}\d{2,4}\b", re.I)
TRAILING_MCC = re.compile(r"/(\d{4})\s*$")
CHANNELS = ["upiout", "upi in", "upi", "pos", "pcd", "ecom", "ecm", "nach", "ach", "neft", "nft", "imps", "rtgs",
            "atm", "chq", "cheque", "emi", "si", "bil", "int", "cms", "mmt"]


def mcc_group(code: int) -> str | None:
    for lo, hi, g in MCC_GROUPS:
        if lo <= code <= hi:
            return g
    return None


def extract_mcc(narration: str) -> int | None:
    m = TRAILING_MCC.search(str(narration))
    if m and m.group(1) != "0000":
        return int(m.group(1))
    return None


def normalise(text: str) -> str:
    """Model input -> token string. Accepts an optional leading "[debit]"/"[credit]" tag."""
    s = str(text)
    tokens: list[str] = []
    m = re.match(r"^\[(debit|credit)\]\s*", s)
    if m:
        tokens.append(f"dir_{m.group(1)}")
        s = s[m.end():]
    mcc = extract_mcc(s)
    head = " " + re.sub(r"[^a-z ]+", " ", s.lower()[:24]) + " "
    for ch in CHANNELS:
        if f" {ch} " in head:
            tokens.append("ch_" + ch.replace(" ", ""))
            break
    if mcc is not None:
        s = TRAILING_MCC.sub(" ", s)
        tokens.append(f"mcc_{mcc}")
        g = mcc_group(mcc)
        if g:
            tokens.append(f"mccg_{g}")
    s = IFSC.sub(" ", s)
    s = MASKED_CARD.sub(" cardno ", s)
    s = re.sub(r"(?<=[a-z])(?=[A-Z][a-z])", " ", s)     # camelCase -> camel Case
    s = s.lower()
    s = re.sub(r"\d+", " ", s)                            # references, phone numbers, store numbers
    s = re.sub(r"[^a-z&]+", " ", s)                       # '@', '/', '.', '*', '-' become separators
    words = [w for w in s.split() if len(w) > 1 or w == "&"]
    return " ".join(tokens + words)
