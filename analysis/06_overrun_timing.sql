-- Q6. When did the main cost overruns start? Monthly variance to budget in 2025.
SELECT v.month_start AS month,
       SUM(CASE WHEN v.branch_code = 'BR002' AND v.line_name = 'Premises' THEN v.variance END) AS harbour_road_premises,
       SUM(CASE WHEN v.line_name = 'Technology' THEN v.variance END)                          AS bank_technology,
       SUM(CASE WHEN v.branch_code = 'BR004' AND v.line_name = 'Impairment' THEN v.variance END) AS riverside_impairment
FROM rpt.v_budget_variance AS v
WHERE YEAR(v.month_start) = 2025
GROUP BY v.month_start
ORDER BY v.month_start;
