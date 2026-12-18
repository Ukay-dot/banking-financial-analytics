-- Q2. What explains the bank's 2025 profit shortfall? Impact of each line on profit vs budget.
-- Income above budget adds to profit; costs above budget reduce it. The impacts sum to the PBT variance.
SELECT v.line_name,
       SUM(v.actual)   AS actual,
       SUM(v.budget)   AS budget,
       SUM(CASE WHEN v.higher_is_better = 1 THEN v.variance ELSE -v.variance END) AS impact_on_profit
FROM rpt.v_budget_variance AS v
WHERE YEAR(v.month_start) = 2025
  AND v.line_name IN ('Interest income', 'Interest expense', 'Non-interest income', 'Staff costs', 'Premises',
                      'Technology', 'Marketing', 'Other operating expenses', 'Impairment')
GROUP BY v.line_name, v.line_order
ORDER BY v.line_order;
