-- Q1. Which branches hit their 2025 profit budget, and by how much did the bank miss?
SELECT COALESCE(b.branch_name, 'Bank total') AS branch,
       SUM(v.actual)   AS pbt_actual,
       SUM(v.budget)   AS pbt_budget,
       SUM(v.variance) AS variance,
       SUM(v.variance) / NULLIF(ABS(SUM(v.budget)), 0) AS variance_pct
FROM rpt.v_budget_variance AS v
JOIN dw.dim_branch AS b ON b.branch_code = v.branch_code
WHERE v.line_name = 'Profit before tax' AND YEAR(v.month_start) = 2025
GROUP BY ROLLUP (b.branch_name)
ORDER BY GROUPING(b.branch_name), SUM(v.variance);
