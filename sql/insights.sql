-- Every insight on the dashboard comes from one of these queries.
-- Blocks are split on "-- name:" and run by wdmmg/store.py with :sid bound to the statement id.

-- name: monthly_summary
-- Income, spend, savings rate, month-over-month change (LAG) and 3-month moving average.
WITH m AS (
    SELECT t.month,
           SUM(CASE WHEN t.direction = 'credit' AND c.is_inflow = 1 THEN t.amount ELSE 0 END) AS income,
           SUM(CASE WHEN t.direction = 'debit'  AND c.is_spend  = 1 THEN t.amount ELSE 0 END) AS spend,
           SUM(CASE WHEN t.direction = 'debit'  AND c.is_spend  = 0 THEN t.amount ELSE 0 END) AS moved_out,
           COUNT(*) AS txns
    FROM transactions t JOIN categories c ON c.name = t.category
    WHERE t.statement_id = :sid
    GROUP BY t.month
)
SELECT month, income, spend, moved_out, txns,
       ROUND(100.0 * (income - spend) / NULLIF(income, 0), 1)                              AS savings_rate_pct,
       LAG(spend) OVER (ORDER BY month)                                                    AS prev_spend,
       ROUND(100.0 * (spend - LAG(spend) OVER (ORDER BY month))
             / NULLIF(LAG(spend) OVER (ORDER BY month), 0), 1)                             AS mom_change_pct,
       ROUND(AVG(spend) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 0) AS spend_3m_avg
FROM m
ORDER BY month;

-- name: category_mom
-- Spend per category per month: MoM change partitioned by category, share of the month's spend.
WITH c AS (
    SELECT month, category, SUM(amount) AS spend, COUNT(*) AS txns
    FROM spend WHERE statement_id = :sid
    GROUP BY month, category
)
SELECT month, category, spend, txns,
       LAG(spend) OVER w                                                              AS prev_spend,
       ROUND(100.0 * (spend - LAG(spend) OVER w) / NULLIF(LAG(spend) OVER w, 0), 1)  AS mom_change_pct,
       ROUND(100.0 * spend / SUM(spend) OVER (PARTITION BY month), 1)                 AS share_pct
FROM c
WINDOW w AS (PARTITION BY category ORDER BY month)
ORDER BY month, spend DESC;

-- name: top_merchants
-- Merchants ranked by spend within each month (DENSE_RANK), top 10 per month.
WITH t AS (
    SELECT month, merchant, category, SUM(amount) AS spend, COUNT(*) AS visits
    FROM spend WHERE statement_id = :sid
    GROUP BY month, merchant, category
)
SELECT * FROM (
    SELECT t.*, DENSE_RANK() OVER (PARTITION BY month ORDER BY spend DESC) AS rnk FROM t
)
WHERE rnk <= 10
ORDER BY month, rnk;

-- name: daily_running
-- Cumulative spend through each month (running SUM window), for the burn-up chart.
WITH d AS (
    SELECT month, txn_date, SUM(amount) AS spend
    FROM spend WHERE statement_id = :sid
    GROUP BY month, txn_date
)
SELECT month, txn_date, spend,
       SUM(spend) OVER (PARTITION BY month ORDER BY txn_date ROWS UNBOUNDED PRECEDING) AS cumulative
FROM d
ORDER BY txn_date;

-- name: weekday_pattern
-- Spend by day of week (0 = Sunday).
SELECT CAST(strftime('%w', txn_date) AS INTEGER) AS dow,
       COUNT(*)              AS txns,
       ROUND(SUM(amount), 0) AS spend,
       ROUND(AVG(amount), 0) AS avg_ticket
FROM spend
WHERE statement_id = :sid AND category NOT IN ('Rent', 'Bills & utilities', 'Insurance')
GROUP BY dow
ORDER BY dow;

-- name: recurring
-- Subscription / standing-charge detector: same merchant in 3+ distinct months with a stable amount
-- (coefficient of variation < 15%, computed without SQRT so it runs on any SQLite build).
WITH s AS (
    SELECT merchant, category,
           COUNT(DISTINCT month)                              AS months,
           COUNT(*)                                           AS charges,
           AVG(amount)                                        AS avg_amount,
           AVG(amount * amount) - AVG(amount) * AVG(amount)   AS var_amount,
           MAX(txn_date)                                      AS last_charged
    FROM spend WHERE statement_id = :sid
    GROUP BY merchant, category
)
SELECT merchant, category, months, ROUND(avg_amount, 0) AS avg_amount, last_charged,
       ROUND(avg_amount * 12.0 * charges / months, 0) AS yearly_cost
FROM s
WHERE months >= 3
  AND charges <= months * 1.5
  AND var_amount <= 0.0225 * avg_amount * avg_amount
ORDER BY yearly_cost DESC;

-- name: biggest_purchases
-- Largest single debits with their percentile among all spend (PERCENT_RANK).
SELECT txn_date, merchant, category, amount,
       ROUND(100.0 * PERCENT_RANK() OVER (ORDER BY amount), 1) AS percentile
FROM spend
WHERE statement_id = :sid AND category NOT IN ('Rent')
ORDER BY amount DESC
LIMIT 15;

-- name: category_totals
-- Lifetime totals per category with rank and cumulative share (Pareto view).
WITH c AS (
    SELECT category, SUM(amount) AS spend, COUNT(*) AS txns
    FROM spend WHERE statement_id = :sid GROUP BY category
)
SELECT category, spend, txns,
       RANK() OVER (ORDER BY spend DESC) AS rnk,
       ROUND(100.0 * SUM(spend) OVER (ORDER BY spend DESC ROWS UNBOUNDED PRECEDING) / SUM(spend) OVER (), 1)
           AS cumulative_share_pct
FROM c
ORDER BY spend DESC;
