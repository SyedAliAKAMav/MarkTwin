-- One row per account and product. Aggregate facts before joining to avoid fanout.
WITH revenue AS (
    SELECT account_id, product, SUM(eur_cents) AS revenue_cents
    FROM erp GROUP BY account_id, product
), pipeline AS (
    SELECT account_id, product, SUM(eur_cents) AS open_pipeline_cents,
           SUM(CAST(eur_cents * probability / 100 AS BIGINT)) AS weighted_pipeline_cents
    FROM crm GROUP BY account_id, product
), base AS (
    SELECT m.account_id, a.name, a.region, a.owner, m.product, m.potential_cents,
           COALESCE(r.revenue_cents, 0) AS revenue_cents,
           COALESCE(p.open_pipeline_cents, 0) AS open_pipeline_cents,
           COALESCE(p.weighted_pipeline_cents, 0) AS weighted_pipeline_cents
    FROM market m JOIN accounts a ON a.account_id = m.account_id
    LEFT JOIN revenue r ON r.account_id=m.account_id AND r.product=m.product
    LEFT JOIN pipeline p ON p.account_id=m.account_id AND p.product=m.product
), gaps AS (
    SELECT *, CASE WHEN potential_cents > revenue_cents THEN potential_cents-revenue_cents ELSE 0 END AS whitespace_cents
    FROM base
)
SELECT *, CASE WHEN whitespace_cents > weighted_pipeline_cents THEN whitespace_cents-weighted_pipeline_cents ELSE 0 END AS uncovered_cents,
       -- Use the same floating-point percentage type in both engines; currency remains integer cents.
       CAST(ROUND(CAST(100 AS DOUBLE) * revenue_cents / potential_cents, 1) AS DOUBLE) AS penetration_pct
FROM gaps
