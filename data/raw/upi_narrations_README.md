---
license: mit
language:
  - en
tags:
  - synthetic
  - fintech
  - upi
  - transaction-categorisation
size_categories:
  - 10K<n<100K
---

# Synthetic Indian bank and UPI narrations (with a small hand-labelled test set)

**`train.csv` is fully synthetic.** It contains no real transactions or personal data. It was produced
by a deterministic generator:
[scripts/generate_synthetic.py](https://github.com/rc-mathew/upi-transaction-categoriser-qlora/blob/main/scripts/generate_synthetic.py).

| File | Rows | What it is |
|---|---|---|
| `train.csv` | 24,000 | Synthetic narrations, balanced over 20 categories, in seven approximate bank layouts (UPI, NACH, NEFT, IMPS, RTGS, card, ATM, bank entries) |
| `test.csv` | 217 | Hand-labelled evaluation set. 35 rows (`bank_format = federal`) follow the layout of a real statement with every name, UPI ID, reference and account number replaced; the rest were drafted |

**Columns:** `narration, direction, category, merchant, channel, upi_type, bank_format, unseen_merchant`.
`unseen_merchant = 1` marks test merchants that never appear in `train.csv`.

Labelling rules, including how merchant category codes (MCC) decide name-less UPI lines:
[docs/labelling_guide.md](https://github.com/rc-mathew/upi-transaction-categoriser-qlora/blob/main/docs/labelling_guide.md).

Used to train [rc-mathew/upi-transaction-categoriser-qwen2.5-1.5b](https://huggingface.co/rc-mathew/upi-transaction-categoriser-qwen2.5-1.5b).

**Limits:** layouts are approximations of real bank formats; merchant names and people are invented or
public brand names; do not treat category frequencies as representative of real spending.
