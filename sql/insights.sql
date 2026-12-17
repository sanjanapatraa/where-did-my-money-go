-- Every insight on the dashboard comes from one of these queries.
-- Blocks are split on "-- name:" and run by wdmmg/db.py.

-- name: monthly_summary
-- Income, spend, savings rate and month-over-month spend change (LAG window).
WITH m AS (
    SELECT month,
           SUM(CASE WHEN direction = 'credit' THEN amount ELSE 0 END) AS income,
           SUM(CASE WHEN direction = 'debit' AND category <> 'Transfers' THEN amount ELSE 0 END) AS spend,
           SUM(CASE WHEN direction = 'debit' AND category = 'Transfers' THEN amount ELSE 0 END) AS transfers,
           COUNT(*) AS txns
    FROM transactions
    GROUP BY month
)
SELECT month, income, spend, transfers, txns,
       ROUND(100.0 * (income - spend) / NULLIF(income, 0), 1)                         AS savings_rate_pct,
       LAG(spend) OVER (ORDER BY month)                                               AS prev_spend,
       ROUND(100.0 * (spend - LAG(spend) OVER (ORDER BY month))
             / NULLIF(LAG(spend) OVER (ORDER BY month), 0), 1)                        AS mom_change_pct,
       ROUND(AVG(spend) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 0) AS spend_3m_avg
FROM m
ORDER BY month;

-- name: category_mom
-- Spend per category per month with month-over-month change, partitioned by category.
WITH c AS (
    SELECT month, category, SUM(amount) AS spend, COUNT(*) AS txns
    FROM transactions
    WHERE direction = 'debit'
    GROUP BY month, category
)
SELECT month, category, spend, txns,
       LAG(spend) OVER w                                                   AS prev_spend,
       ROUND(100.0 * (spend - LAG(spend) OVER w) / NULLIF(LAG(spend) OVER w, 0), 1) AS mom_change_pct,
       ROUND(100.0 * spend / SUM(spend) OVER (PARTITION BY month), 1)      AS share_pct
FROM c
WINDOW w AS (PARTITION BY category ORDER BY month)
ORDER BY month, spend DESC;

-- name: top_merchants
-- Merchants ranked by spend within each month (DENSE_RANK).
WITH t AS (
    SELECT month, merchant, category, SUM(amount) AS spend, COUNT(*) AS visits
    FROM transactions
    WHERE direction = 'debit' AND category <> 'Transfers'
    GROUP BY month, merchant, category
)
SELECT * FROM (
    SELECT t.*, DENSE_RANK() OVER (PARTITION BY month ORDER BY spend DESC) AS rnk
    FROM t
)
WHERE rnk <= 10
ORDER BY month, rnk;

-- name: daily_running
-- Cumulative spend through each month, for the "burn-down" chart.
WITH d AS (
    SELECT month, txn_date, SUM(amount) AS spend
    FROM transactions
    WHERE direction = 'debit' AND category <> 'Transfers'
    GROUP BY month, txn_date
)
SELECT month, txn_date, spend,
       SUM(spend) OVER (PARTITION BY month ORDER BY txn_date ROWS UNBOUNDED PRECEDING) AS cumulative
FROM d
ORDER BY txn_date;

-- name: weekday_pattern
-- Average spend by day of week (0 = Sunday in SQLite's strftime('%w')).
SELECT CAST(strftime('%w', txn_date) AS INTEGER) AS dow,
       COUNT(*)                                   AS txns,
       ROUND(SUM(amount), 0)                      AS spend,
       ROUND(AVG(amount), 0)                      AS avg_ticket
FROM transactions
WHERE direction = 'debit' AND category NOT IN ('Transfers', 'Rent', 'Bills & Utilities', 'Subscriptions')
GROUP BY dow
ORDER BY dow;

-- name: recurring
-- Likely subscriptions/standing charges: same merchant charged in 3+ distinct months
-- with a stable amount (coefficient of variation under 15%).
WITH s AS (
    SELECT merchant, category,
           COUNT(DISTINCT month) AS months,
           AVG(amount)           AS avg_amount,
           AVG(amount * amount) - AVG(amount) * AVG(amount) AS var_amount,
           MAX(txn_date)         AS last_charged
    FROM transactions
    WHERE direction = 'debit' AND category NOT IN ('Transfers', 'Rent')
    GROUP BY merchant, category
)
SELECT merchant, category, months, ROUND(avg_amount, 0) AS avg_amount, last_charged,
       ROUND(avg_amount * 12, 0) AS yearly_cost
FROM s
WHERE months >= 3
  AND var_amount <= 0.0225 * avg_amount * avg_amount   -- i.e. std/mean < 0.15, without needing SQRT()
ORDER BY avg_amount DESC;

-- name: biggest_purchases
SELECT txn_date, merchant, category, amount,
       ROUND(100.0 * PERCENT_RANK() OVER (ORDER BY amount), 1) AS percentile
FROM transactions
WHERE direction = 'debit' AND category NOT IN ('Transfers', 'Rent')
ORDER BY amount DESC
LIMIT 15;
