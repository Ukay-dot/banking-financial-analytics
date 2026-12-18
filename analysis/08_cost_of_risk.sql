-- Q8. Is credit quality deteriorating anywhere? Annualised cost of risk by half-year, 2025.
WITH halves AS
(
    SELECT branch_code,
           CASE WHEN MONTH(month_start) <= 6 THEN 'H1' ELSE 'H2' END AS half,
           SUM(impairment) * 2 AS impairment_annualised,
           AVG(loans) AS avg_loans
    FROM rpt.v_branch_month
    WHERE scenario = 'Actual' AND YEAR(month_start) = 2025
    GROUP BY branch_code, CASE WHEN MONTH(month_start) <= 6 THEN 'H1' ELSE 'H2' END
)
SELECT b.branch_name AS branch,
       h1.impairment_annualised / h1.avg_loans AS cost_of_risk_h1_pct,
       h2.impairment_annualised / h2.avg_loans AS cost_of_risk_h2_pct,
       (h2.impairment_annualised / h2.avg_loans) / (h1.impairment_annualised / h1.avg_loans) AS h2_vs_h1_multiple
FROM halves AS h1
JOIN halves AS h2 ON h2.branch_code = h1.branch_code AND h2.half = 'H2'
JOIN dw.dim_branch AS b ON b.branch_code = h1.branch_code
WHERE h1.half = 'H1'
ORDER BY h2_vs_h1_multiple DESC;
