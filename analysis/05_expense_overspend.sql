-- Q5. Where did 2025 operating expenses overrun budget? Largest overruns by branch and cost line.
SELECT TOP (8)
       b.branch_name AS branch,
       v.line_name AS cost_line,
       SUM(v.actual)   AS actual,
       SUM(v.budget)   AS budget,
       SUM(v.variance) AS overrun,
       SUM(v.variance) / NULLIF(SUM(v.budget), 0) AS overrun_pct,
       SUM(CASE WHEN v.variance > 0 THEN 1 ELSE 0 END) AS months_over_budget
FROM rpt.v_budget_variance AS v
JOIN dw.dim_branch AS b ON b.branch_code = v.branch_code
WHERE YEAR(v.month_start) = 2025
  AND v.line_name IN ('Staff costs', 'Premises', 'Technology', 'Marketing', 'Other operating expenses', 'Impairment')
GROUP BY b.branch_name, v.line_name
ORDER BY SUM(v.variance) DESC;
