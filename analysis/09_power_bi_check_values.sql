-- Reference values for checking the Power BI measures: 2025 actuals by branch and for the bank.
SELECT COALESCE(b.branch_name, 'Bank total') AS branch,
       k.net_interest_income,
       k.operating_income,
       k.operating_expenses,
       k.impairment,
       k.profit_before_tax,
       k.net_interest_margin  AS nim_pct,
       k.cost_to_income_ratio AS cost_to_income_pct,
       k.cost_of_risk         AS cost_of_risk_pct,
       k.closing_loans,
       k.closing_deposits
FROM rpt.v_kpi_year AS k
LEFT JOIN dw.dim_branch AS b ON b.branch_code = k.branch_code
WHERE k.scenario = 'Actual' AND k.[year] = 2025
ORDER BY CASE WHEN k.branch_code = 'ALL' THEN 1 ELSE 0 END, k.branch_code;
