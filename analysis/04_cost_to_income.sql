-- Q4. Which branches are least efficient in 2025, and is it a cost or an income problem?
-- cost_to_assets_pct = operating expenses / average earning assets: cost relative to the size of the book.
SELECT COALESCE(b.branch_name, 'Bank total') AS branch,
       k.operating_income,
       k.operating_expenses,
       k.cost_to_income_ratio AS cost_to_income_pct,
       k.operating_expenses / NULLIF(k.avg_earning_assets, 0) AS cost_to_assets_pct,
       k.avg_earning_assets,
       k.profit_before_tax
FROM rpt.v_kpi_year AS k
LEFT JOIN dw.dim_branch AS b ON b.branch_code = k.branch_code
WHERE k.scenario = 'Actual' AND k.[year] = 2025
ORDER BY CASE WHEN k.branch_code = 'ALL' THEN 1 ELSE 0 END, k.cost_to_income_ratio DESC;
