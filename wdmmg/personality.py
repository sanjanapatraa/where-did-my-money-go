"""Spending personality: a label from category shares of discretionary spend and the savings rate."""
from __future__ import annotations

import pandas as pd

PERSONAS = {
    "The Midnight Snacker": ("🍕", "Food is your love language. Your delivery partner knows your gate code."),
    "The Jet Setter": ("✈️", "Cabs, trains and flights take the biggest slice. The world is your commute."),
    "The Cart Champion": ("🛍️", "Add-to-cart is cardio. Sale season is your season."),
    "The Binge Watcher": ("📺", "Streaming, tickets and games: you pay for entertainment and enjoy every rupee."),
    "The Home Chef": ("🥦", "Groceries over takeout. Your fridge is better stocked than most restaurants."),
    "The Wellness Warrior": ("💊", "Health comes first, and the pharmacy bills prove it."),
    "The Cash Ghost": ("👻", "Most of your money leaves as cash. Even this app can't see where it went."),
    "The Steady Saver": ("🧘", "Bills paid, savings on track, no impulse buys in sight."),
    "The Balanced Spender": ("⚖️", "No single category runs your life. Calm, even, sensible."),
}
RULES = [  # category, share of discretionary spend that triggers the label
    ("Cash withdrawal", 0.40, "The Cash Ghost"),
    ("Food & dining", 0.28, "The Midnight Snacker"),
    ("Shopping", 0.28, "The Cart Champion"),
    ("Travel & transport", 0.28, "The Jet Setter"),
    ("Entertainment & subscriptions", 0.18, "The Binge Watcher"),
    ("Groceries", 0.28, "The Home Chef"),
    ("Health", 0.15, "The Wellness Warrior"),
]
FIXED = {"Rent", "Bills & utilities", "Insurance", "Bank charges & penalties"}


def spending_personality(txns: pd.DataFrame, spend_categories: list[str], inflow_categories: list[str]) -> dict:
    debit = txns[txns["direction"] == "debit"]
    spend = debit[debit["category"].isin(spend_categories)]
    disc = spend[~spend["category"].isin(FIXED)]
    total = disc["amount"].sum()
    shares = (disc.groupby("category")["amount"].sum() / total).sort_values(ascending=False) if total else pd.Series()
    income = txns.loc[(txns["direction"] == "credit") & txns["category"].isin(inflow_categories), "amount"].sum()
    savings_rate = float((income - spend["amount"].sum()) / income) if income else 0.0
    hits = [(shares.get(c, 0) / t, label) for c, t, label in RULES if shares.get(c, 0) >= t]
    if hits:
        label = max(hits)[1]
    elif savings_rate >= 0.30:
        label = "The Steady Saver"
    else:
        label = "The Balanced Spender"
    emoji, blurb = PERSONAS[label]
    return {"label": label, "emoji": emoji, "blurb": blurb, "shares": shares, "savings_rate": savings_rate}
