-- Q7. Where is the balance sheet growing? Year-on-year growth in closing loans and deposits, 2025.
SELECT COALESCE(b.branch_name, 'Bank total') AS branch,
       cur.closing_loans,
       cur.closing_loans / prev.closing_loans - 1       AS loan_growth_pct,
       cur.closing_deposits,
       cur.closing_deposits / prev.closing_deposits - 1 AS deposit_growth_pct,
       bud.closing_deposits / prev.closing_deposits - 1 AS deposit_growth_budget_pct,
       cur.loan_to_deposit_ratio                        AS loan_to_deposit_pct
FROM rpt.v_kpi_year AS cur
JOIN rpt.v_kpi_year AS prev ON prev.scenario = 'Actual' AND prev.[year] = 2024 AND prev.branch_code = cur.branch_code
JOIN rpt.v_kpi_year AS bud  ON bud.scenario = 'Budget' AND bud.[year] = 2025 AND bud.branch_code = cur.branch_code
LEFT JOIN dw.dim_branch AS b ON b.branch_code = cur.branch_code
WHERE cur.scenario = 'Actual' AND cur.[year] = 2025
ORDER BY CASE WHEN cur.branch_code = 'ALL' THEN 1 ELSE 0 END, deposit_growth_pct DESC;
