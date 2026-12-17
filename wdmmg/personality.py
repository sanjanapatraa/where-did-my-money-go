"""Turn spending ratios into a "spending personality" label."""
from __future__ import annotations

import pandas as pd

PERSONAS = {
    "The Midnight Snacker": ("🍕", "Food delivery is your love language. Your delivery partner knows your gate code."),
    "The Jet Setter": ("✈️", "Cabs, trains and flights eat the biggest slice. The world is your commute."),
    "The Cart Champion": ("🛍️", "Add-to-cart is a cardio exercise for you. Sale season is your season."),
    "The Subscription Collector": ("📺", "So many streaming apps, so little time to watch them all."),
    "The Experience Hunter": ("🎟️", "Concerts, movies, games: you spend on memories, not things."),
    "The Home Chef": ("🥦", "Groceries over takeout. Your fridge is better stocked than most restaurants."),
    "The Wellness Warrior": ("💊", "Health comes first, and your pharmacy bills prove it."),
    "The Steady Saver": ("🧘", "Bills paid, savings on track, no impulse buys in sight. Respect."),
    "The Balanced Spender": ("⚖️", "No single category runs your life. Calm, even, sensible."),
}

RULES = [  # (category, share of discretionary spend that triggers the label)
    ("Food & Dining", 0.30, "The Midnight Snacker"),
    ("Shopping", 0.30, "The Cart Champion"),
    ("Travel", 0.30, "The Jet Setter"),
    ("Entertainment", 0.18, "The Experience Hunter"),
    ("Subscriptions", 0.12, "The Subscription Collector"),
    ("Groceries", 0.30, "The Home Chef"),
    ("Health", 0.15, "The Wellness Warrior"),
]
DISCRETIONARY_EXCLUDE = {"Transfers", "Income", "Rent", "Bills & Utilities"}


def spending_personality(df: pd.DataFrame) -> dict:
    debits = df[df["direction"] == "debit"]
    disc = debits[~debits["category"].isin(DISCRETIONARY_EXCLUDE)]
    shares = (disc.groupby("category")["amount"].sum() / max(disc["amount"].sum(), 1)).sort_values(ascending=False)
    income = df.loc[df["direction"] == "credit", "amount"].sum()
    spend = debits.loc[debits["category"] != "Transfers", "amount"].sum()
    savings_rate = (income - spend) / income if income else 0.0

    # Pick the rule whose threshold is exceeded by the widest margin.
    scored = [(shares.get(cat, 0) / thr, label) for cat, thr, label in RULES if shares.get(cat, 0) >= thr]
    if scored:
        label = max(scored)[1]
    elif savings_rate >= 0.35:
        label = "The Steady Saver"
    else:
        label = "The Balanced Spender"
    emoji, blurb = PERSONAS[label]
    return {"label": label, "emoji": emoji, "blurb": blurb, "shares": shares, "savings_rate": savings_rate}
