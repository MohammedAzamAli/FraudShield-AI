-- Two independent rankings per simulated day. Outcomes never affect either order.
WITH ranked AS (
    SELECT cohort, day_no, outcome,
           ROW_NUMBER() OVER (
               PARTITION BY cohort, day_no ORDER BY model_score DESC, tie_key, sample_id
           ) AS by_model,
           ROW_NUMBER() OVER (
               PARTITION BY cohort, day_no ORDER BY amount DESC, tie_key, sample_id
           ) AS by_amount
    FROM fs_review_samples
    WHERE run_id = :run_id
), capacities AS (
    SELECT 'validation' AS cohort, 25 AS budget
    UNION ALL SELECT 'validation', 50
    UNION ALL SELECT 'validation', 100
    UNION ALL SELECT 'validation', 200
    UNION ALL SELECT 'test', 100
)
SELECT r.cohort, r.day_no, c.budget, COUNT(*) AS transactions,
       SUM(outcome) AS fraud_cases,
       SUM(CASE WHEN by_model <= c.budget THEN 1 ELSE 0 END) AS reviews,
       SUM(CASE WHEN by_model <= c.budget THEN outcome ELSE 0 END) AS model_found,
       SUM(CASE WHEN by_amount <= c.budget THEN outcome ELSE 0 END) AS amount_found,
       SUM(CASE WHEN by_amount <= c.budget AND by_model <= c.budget THEN 1 ELSE 0 END) AS overlap
FROM ranked r JOIN capacities c ON c.cohort = r.cohort
GROUP BY r.cohort, r.day_no, c.budget
ORDER BY r.cohort DESC, c.budget, r.day_no
