-- Q3. How did the net interest margin move through 2025, and why?
SELECT a.month_start AS month,
       a.yield_on_earning_assets AS asset_yield_pct,
       a.cost_of_deposits        AS deposit_cost_pct,
       a.net_interest_margin     AS nim_pct,
       b.net_interest_margin     AS nim_budget_pct
FROM rpt.v_kpi_month AS a
JOIN rpt.v_kpi_month AS b ON b.scenario = 'Budget' AND b.branch_code = a.branch_code AND b.month_start = a.month_start
WHERE a.scenario = 'Actual' AND a.branch_code = 'ALL' AND YEAR(a.month_start) = 2025
ORDER BY a.month_start;
