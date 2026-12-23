<div align="center">

# 💸 Where Did My Money Go?

**Upload a bank statement → find out you spent ₹8,847 on BigBasket this month, what quietly renews every month,
which payments look wrong, and what next month will cost.**

[![Open the live app](https://img.shields.io/badge/▶_Open_the_live_app-7C5CFF?style=for-the-badge)](https://where-did-my-money-go-n6dby79yx8cugmvkmc8ww6.streamlit.app)

![CI](https://github.com/sanjanapatraa/where-did-my-money-go/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.68-FF4B4B?logo=streamlit&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.10-F7931E?logo=scikitlearn&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-window_functions-003B57?logo=sqlite&logoColor=white)
![Tests](https://img.shields.io/badge/tests-48_passing-34D399)
![License](https://img.shields.io/badge/license-MIT-blue)

</div>

An end-to-end personal-finance intelligence app: NLP transaction categorisation, a relational SQL analytics
layer, a forecaster trained on 4,500 real bank accounts, explainable anomaly detection, and a premium
multi-page Streamlit interface with a human-in-the-loop teaching workflow.

> Final-year B.Tech CSE project · Python · scikit-learn · SQLite · Streamlit · Plotly

<p align="center"><img src="docs/motion.gif" width="800" alt="Animated tour: aurora background, page transitions, scroll reveals"><br>
<sub>Animated tour of the live app · <a href="docs/motion-preview.mp4">full 37-second video</a></sub></p>

### At a glance

| | |
|---|---|
| 🧠 **94.0%** accuracy | 20-class categoriser on a hand-labelled test set it never trained on (87% on merchants it has never seen) |
| 📈 **12% better** | next-month forecast error than the strongest baseline, tested on 50,735 real account-months |
| 🗄️ **8 SQL insights** | window functions (LAG, DENSE_RANK, PERCENT_RANK, running SUM) over a per-session SQLite database |
| 🔒 **Private by design** | statements stay in the browser session's memory; nothing is stored |
| ✅ **48 tests** | data, parser security, model metrics, SQL, anomalies, forecast and every UI page, run on every push |

### Screenshots

| Dashboard | Merchants & subscriptions |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Merchants](docs/screenshots/merchants.png) |
| **Forecast & what-if** | **Unusual activity** |
| ![Forecast](docs/screenshots/forecast.png) | ![Unusual activity](docs/screenshots/alerts.png) |
| **Spending personality** | **Transactions: review & teach** |
| ![Personality](docs/screenshots/personality.png) | ![Transactions](docs/screenshots/transactions.png) |
| **Model lab** | **Home** |
| ![Model lab](docs/screenshots/model-lab.png) | ![Home](docs/screenshots/home.png) |

<p align="center"><img src="docs/screenshots/phone.png" width="260" alt="The dashboard on a phone"><br><sub>Works on phones too.</sub></p>

---

## Results (reproducible, from independent test sets)

### Transaction categoriser: 20 classes, Indian bank narrations

Evaluated on a **hand-labelled** test set of 217 narrations that is never used for training or model selection.

| Setup (ablation) | Accuracy | Macro F1 |
|---|---|---|
| Majority class | 6.5% | 0.006 |
| TF-IDF on raw text, UPI data only | 80.6% | 0.812 |
| + engineered features (MCC codes, UPI handles, channel, direction) | 87.6% | 0.878 |
| + two more public datasets (logistic regression) | 90.3% | 0.903 |
| + soft vote with complement naive Bayes | 91.2% | 0.912 |
| **+ rules from the dataset's published labelling guide (final)** | **94.0%** | **0.942** |

| Slice of the test set | n | Accuracy |
|---|---|---|
| Merchants seen in training | 147 | 97.3% |
| Merchants **never** seen in training | 70 | 87.1% |
| Rows in a real bank's statement layout | 35 | 91.4% |
| Predictions with confidence ≥ 45% (95% of rows) | 207 | 96.1% |

Calibration error (ECE) is 0.074 (0.068 for the model alone). The regularisation strength and the LR / naive-Bayes vote weight (60/40)
were chosen by 3-fold **merchant-grouped** cross-validation, where validation merchants never appear in
training: macro F1 0.889 ± 0.016 for logistic regression alone, 0.902 ± 0.011 for the ensemble. The test set
was scored once, after selection. A pretrained static word-embedding model was also tried and dropped: it
added only 0.3 points in cross-validation, and a pretrained sentence encoder (BAAI/bge-small-en-v1.5) blended
with the model gave no gain at any weight.

**The rule layer** (`wdmmg/rules.py`) copies the tie-breakers of the dataset's
[labelling guide](https://github.com/rc-mathew/upi-transaction-categoriser-qlora/blob/main/docs/labelling_guide.md),
the same guide used to label the test set: an explicit word wins (RENT, EMI, SALARY, REFUND, ATM, CC PAYMENT…),
then a merchant the guide names (Swiggy/Zomato, BigBasket/Licious/Country Delight, BookMyShow, CRED…). A rule is kept
only if it is at least 98% right on the **training** labels (23 of 28 kept); the test set played no part. On the test
set the rules fired on 92 rows, fixed 8 model mistakes and caused 2. Because the guide names a few brands that also
appear among the "unseen" test merchants, read the unseen-merchant gain as partly the guide's knowledge, not the
model's. For comparison, the dataset author's fine-tuned 1.5B-parameter LLM reports macro F1 0.92 on this test set.
On your own statements, your corrections always come first, then the guide rules, then the model.

### Spend forecaster: one month ahead, real bank accounts

Trained on real Berka PKDD'99 transactions up to Dec 1997, tested on **every account-month of 1998**
(50,735 forecasts across 4,297 accounts).

| Method | WAPE | Median APE | sMAPE | MASE |
|---|---|---|---|---|
| Naive (last month) | 60.8% | 41.4% | 56.7% | 1.74 |
| Seasonal naive (same month last year) | 59.1% | 38.6% | 57.4% | 1.76 |
| 3-month moving average | 53.2% | 41.9% | 53.6% | 1.48 |
| 6-month median | 47.9% | 34.7% | 49.1% | 1.33 |
| Ridge regression (global) | 63.4% | 53.1% | 58.5% | 1.80 |
| **Gradient boosting, global, absolute-error loss (ours)** | **42.1%** | **28.9%** | **43.3%** | **1.16** |

That is **12% lower WAPE than the strongest baseline** and 31% lower than naive. Quantile models give an
80% prediction interval with 76% empirical coverage, slightly overconfident, as reported in the app.
Individual monthly spending is very noisy, so every method's MASE is above 1 against the in-sample naive
scale; the comparison between methods is what matters.

> Resume line: *Built a personal-finance analytics app: TF-IDF + logistic-regression categoriser
> (94.0% accuracy / 0.94 macro-F1 on a hand-labelled test set), gradient-boosting spend forecaster trained
> on 1M real bank transactions (WAPE 42% vs 48% best baseline), SQL window-function analytics, deployed on
> Streamlit.*

---

## Features

| Page | What it does |
|---|---|
| **Home** | Upload CSV/PDF or open a demo (real Berka account, or illustrative Indian UPI statement) |
| **Dashboard** | Animated headline, KPI cards, category donut, month-over-month movers, stacked monthly trend with 3-month moving average, burn-up vs last month |
| **Merchants & subscriptions** | Top merchants per month (DENSE_RANK), weekday polar chart, recurring-charge detector with yearly cost, Pareto chart, biggest payments (PERCENT_RANK) |
| **Unusual activity** | Explainable anomaly detection: robust z-score outliers per category, duplicate charges, new big-ticket merchants |
| **Forecast & what-if** | Next-month forecast with 80% interval, per-category split, savings simulator sliders |
| **Personality** | Spending persona (The Midnight Snacker, The Cash Ghost, The Steady Saver…) with a chart showing exactly why |
| **Transactions** | Search and filter, low-confidence review queue, **teach the model** (a correction becomes a merchant rule), per-prediction explanation of which tokens pushed the decision, safe CSV export |
| **Model lab** | Metrics, ablation, confusion matrix, per-class F1, forecaster benchmark, permutation importance, account-level backtest explorer, live classifier playground, every SQL query with its result |
| **Data & privacy** | Dataset provenance, licences, privacy and security notes |

### Motion and interaction design

A custom motion layer (`ui/fx.py`) sits on top of Streamlit: a living aurora background with drifting ₹ sparks
that lean towards the pointer, a circular page-transition curtain that opens from where you clicked, scroll-reveal
with blur and stagger, charts that wipe in, numbers that count up, cards with a pointer spotlight, 3D tilt and a
rotating neon border, magnetic buttons, a glowing scroll-progress bar and a confetti burst when your spending
personality is revealed. Touch screens get a lighter version, the OS "reduce motion" setting turns all movement
off, and without JavaScript every element simply stays visible.

The Home page has an animated "how it works" showcase (`ui/scenes.py`): four SVG scenes (read, understand, query,
predict) that boot with a typed terminal line and a scan sweep, then build piece by piece from the numbers of the
statement you loaded, including a live prediction from the trained categoriser. Play them one at a time, run all four
at once, or replay. Page changes type a matching `wdmmg open --page …` line on the transition curtain.

A second layer (`ui/fx_show.py`) turns it up: five page transitions take turns (circle curtain, falling
shutters, a tile storm from where you clicked, a diagonal neon blade, an RGB glitch), every chart builds itself
(bars grow from zero, donut and sunburst slices spin in, lines draw, calendar squares pop, Sankey streams pour) under
a scan line with a typed `> render …` tag, headings decode from random glyphs, number cards flip in with sparklines,
the dashboard headline boots like a terminal before a coin burst, a live tape of your transactions scrolls past, and
a ghost cursor shows first-time visitors what can be clicked. A switch in the corner flips between full and calm
motion; calm is the default when the device asks for reduced motion.

The dashboard is interactive: a money-flow (Sankey) diagram from income to categories and savings, a sunburst you
click to zoom from category into merchants, bars you click to drill into a category, a spending calendar where
clicking a day lists that day's payments, and a "Play your year" race that animates running totals month by month.

## Architecture

```mermaid
flowchart LR
    U[CSV / PDF upload] --> P[parser.py<br/>validate · detect bank format · sanitise]
    P --> C[categoriser.py<br/>textprep tokens → TF-IDF word+char →<br/>LogReg + naive Bayes soft vote<br/>+ merchant consistency + user rules]
    C --> S[(SQLite per session<br/>statements · transactions · categories · corrections · spend view)]
    S --> Q[sql/insights.sql<br/>LAG · DENSE_RANK · running SUM · PERCENT_RANK]
    C --> A[anomaly.py]
    C --> F[forecast.py<br/>global HistGBM + quantiles]
    Q & A & F --> UI[Streamlit UI<br/>9 pages · Plotly · custom design system]
    D1[(3 public labelled datasets)] -. ml/train_categoriser.py .-> C
    D2[(Berka: 1M real transactions)] -. ml/train_forecaster.py .-> F
```

```
wdmmg/            core library (no Streamlit imports)
  datasets.py     load + harmonise + validate the public datasets onto one 20-class taxonomy
  textprep.py     feature engineering: MCC (ISO 18245) codes and groups, channel, UPI handle splitting
  categoriser.py  LR + naive-Bayes soft vote, merchant keys, merchant-level consistency, explanations
  parser.py       CSV/PDF parsing with upload security checks
  store.py        SQLite data layer (schema, ingestion, corrections, named queries)
  forecast.py     scale-free features + global gradient-boosting forecaster
  anomaly.py      explainable unusual-transaction checks
  personality.py  persona rules
  pipeline.py     service layer: upload → analysis
sql/              schema.sql, insights.sql
ml/               train_categoriser.py, train_forecaster.py (selection, ablation, metrics, model cards)
ui/               theme.py (design system), state.py (session), pages.py
models/           trained models + JSON model cards
reports/          confusion matrix, test errors, forecast backtest sample
data/raw          public datasets (MIT) · data/processed Berka monthly table · data/demo demo statements
tests/            48 tests: data, features, parser security, model metrics, SQL, anomalies, forecast, every UI page
```

## Data

See [DATA.md](DATA.md) for sources, licences and how each was used. In short: three published, MIT-licensed
labelled transaction datasets for training (65,589 rows after cleaning), an independent hand-labelled test set,
and the real, anonymised Berka PKDD'99 bank dataset (1,056,320 transactions) for forecasting. No public dataset
of *real labelled* Indian narrations exists (they are private), which is why the categoriser is judged only on
the hand-labelled set.

## Security & privacy

* Uploads are processed in a private in-memory SQLite database per browser session. Nothing is written to disk.
* File checks: 10 MB limit, content sniffing (PDF magic bytes vs extension), encoding detection, 50k-row cap,
  control-character stripping, length limits.
* Parameterised SQL everywhere (tested against an injection string), HTML escaping for every user string shown
  in custom components, CSV export protected against spreadsheet formula injection.

## Run locally

```bash
pip install -r requirements-dev.txt
streamlit run app.py
pytest -q                                    # 48 tests

# Reproduce the models and every number above
git clone https://github.com/jlacko/berka-dataset /tmp/berka
python scripts/build_demo_data.py /tmp/berka
python ml/train_categoriser.py               # about 10 minutes
python ml/train_forecaster.py                # about 30 seconds
```

## Deploy (Streamlit Community Cloud, free)

Live at **[where-did-my-money-go-n6dby79yx8cugmvkmc8ww6.streamlit.app](https://where-did-my-money-go-n6dby79yx8cugmvkmc8ww6.streamlit.app)**. To deploy your own copy:

1. Sign in at [share.streamlit.io](https://share.streamlit.io) with GitHub.
2. **Create app** → repository `sanjanapatraa/where-did-my-money-go`, branch `main`, main file `app.py`.
3. **Advanced settings** → Python **3.12**. No secrets needed.
4. Pick a custom URL (for example `where-did-my-money-go.streamlit.app`) and click **Deploy**.

## Limitations

* The categoriser's training narrations are generated by their publishers; real-world accuracy on unfamiliar
  banks may be lower than the test set suggests. The review queue and merchant rules exist for that reason.
* Merchants never seen in training reach 80% accuracy versus 97% for known ones.
* Forecast intervals are slightly too narrow (76% coverage for a nominal 80%).
* Scanned (image-only) PDFs are not supported.
