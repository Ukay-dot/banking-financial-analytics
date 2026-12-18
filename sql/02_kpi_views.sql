/*
    KPI views: the single definition of every measure in this project.
    The Power BI measures in powerbi/measures.dax implement the same formulas,
    and docs/analysis_results.md lists the values they must reproduce.

    Definitions
      Net interest income (NII)  = interest income - interest expense
      Operating income           = NII + fee and commission income + other operating income
      Operating expenses         = staff + premises + technology + marketing + other (excl. impairment)
      Profit before tax (PBT)    = operating income - operating expenses - impairment
      Earning assets             = loans + treasury placements (month-end)
      Net interest margin (NIM)  = NII, annualised / average month-end earning assets
      Cost-to-income ratio (CIR) = operating expenses / operating income
      Cost of risk               = impairment, annualised / average month-end loans
      Loan-to-deposit ratio      = closing loans / closing deposits
*/

-- One row per scenario (Actual / Budget), branch and month, with every P&L line and balance.
CREATE OR ALTER VIEW rpt.v_branch_month
AS
WITH amounts AS
(
    SELECT 'Actual' AS scenario, month_start, branch_code, gl_account_code, amount FROM dw.fact_gl_actual
    UNION ALL
    SELECT 'Budget', month_start, branch_code, gl_account_code, amount FROM dw.fact_budget
),
lines AS
(
    SELECT a.scenario,
           a.month_start,
           a.branch_code,
           SUM(CASE WHEN g.report_line = 'Interest income' THEN a.amount ELSE 0 END)           AS interest_income,
           SUM(CASE WHEN g.report_line = 'Interest expense' THEN a.amount ELSE 0 END)          AS interest_expense,
           SUM(CASE WHEN g.report_line = 'Fee and commission income' THEN a.amount ELSE 0 END) AS fee_income,
           SUM(CASE WHEN g.report_line = 'Other operating income' THEN a.amount ELSE 0 END)    AS other_income,
           SUM(CASE WHEN g.report_line = 'Staff costs' THEN a.amount ELSE 0 END)               AS staff_costs,
           SUM(CASE WHEN g.report_line = 'Premises' THEN a.amount ELSE 0 END)                  AS premises_costs,
           SUM(CASE WHEN g.report_line = 'Technology' THEN a.amount ELSE 0 END)                AS technology_costs,
           SUM(CASE WHEN g.report_line = 'Marketing' THEN a.amount ELSE 0 END)                 AS marketing_costs,
           SUM(CASE WHEN g.report_line = 'Other operating expenses' THEN a.amount ELSE 0 END)  AS other_operating_expenses,
           SUM(CASE WHEN g.line_type = 'Impairment' THEN a.amount ELSE 0 END)                  AS impairment,
           SUM(CASE WHEN g.report_line = 'Loans' THEN a.amount ELSE 0 END)                     AS loans,
           SUM(CASE WHEN g.report_line = 'Treasury assets' THEN a.amount ELSE 0 END)           AS treasury_assets,
           SUM(CASE WHEN g.report_line = 'Deposits' THEN a.amount ELSE 0 END)                  AS deposits
    FROM amounts AS a
    JOIN dw.dim_gl_account AS g ON g.gl_account_code = a.gl_account_code
    GROUP BY a.scenario, a.month_start, a.branch_code
)
SELECT l.*,
       d.net_interest_income,
       d.non_interest_income,
       d.net_interest_income + d.non_interest_income AS operating_income,
       d.operating_expenses,
       d.net_interest_income + d.non_interest_income - d.operating_expenses - l.impairment AS profit_before_tax,
       l.loans + l.treasury_assets AS earning_assets
FROM lines AS l
CROSS APPLY
(
    SELECT l.interest_income - l.interest_expense AS net_interest_income,
           l.fee_income + l.other_income AS non_interest_income,
           l.staff_costs + l.premises_costs + l.technology_costs + l.marketing_costs
             + l.other_operating_expenses AS operating_expenses
) AS d;
GO

/*
    Yearly KPIs per branch and for the whole bank (branch_code = 'ALL').
    GROUPING SETS produces both levels in one pass. Ratios at bank level are
    recomputed from bank totals, never averaged across branches.
*/
CREATE OR ALTER VIEW rpt.v_kpi_year
AS
WITH flagged AS
(
    SELECT m.*,
           YEAR(m.month_start) AS [year],
           CASE WHEN m.month_start = MAX(m.month_start) OVER (PARTITION BY m.scenario, YEAR(m.month_start))
                THEN 1 ELSE 0 END AS is_closing_month
    FROM rpt.v_branch_month AS m
),
yearly AS
(
    SELECT scenario,
           [year],
           CASE WHEN GROUPING(branch_code) = 1 THEN 'ALL' ELSE branch_code END AS branch_code,
           COUNT(DISTINCT month_start)  AS months,
           SUM(interest_income)          AS interest_income,
           SUM(interest_expense)         AS interest_expense,
           SUM(net_interest_income)      AS net_interest_income,
           SUM(non_interest_income)      AS non_interest_income,
           SUM(operating_income)         AS operating_income,
           SUM(operating_expenses)       AS operating_expenses,
           SUM(impairment)               AS impairment,
           SUM(profit_before_tax)        AS profit_before_tax,
           -- Summed over branches and months, divided by months: the average monthly total.
           SUM(earning_assets) / COUNT(DISTINCT month_start) AS avg_earning_assets,
           SUM(loans) / COUNT(DISTINCT month_start)          AS avg_loans,
           SUM(deposits) / COUNT(DISTINCT month_start)       AS avg_deposits,
           SUM(CASE WHEN is_closing_month = 1 THEN loans END)    AS closing_loans,
           SUM(CASE WHEN is_closing_month = 1 THEN deposits END) AS closing_deposits
    FROM flagged
    GROUP BY GROUPING SETS ((scenario, [year], branch_code), (scenario, [year]))
)
SELECT y.*,
       CAST(y.net_interest_income * 12 / y.months / NULLIF(y.avg_earning_assets, 0) AS DECIMAL(9, 6)) AS net_interest_margin,
       CAST(y.operating_expenses / NULLIF(y.operating_income, 0) AS DECIMAL(9, 6))                     AS cost_to_income_ratio,
       CAST(y.impairment * 12 / y.months / NULLIF(y.avg_loans, 0) AS DECIMAL(9, 6))                   AS cost_of_risk,
       CAST(y.closing_loans / NULLIF(y.closing_deposits, 0) AS DECIMAL(9, 6))                         AS loan_to_deposit_ratio
FROM yearly AS y;
GO

-- Monthly KPIs per branch and for the whole bank (branch_code = 'ALL'), for trend analysis.
CREATE OR ALTER VIEW rpt.v_kpi_month
AS
WITH monthly AS
(
    SELECT scenario,
           month_start,
           CASE WHEN GROUPING(branch_code) = 1 THEN 'ALL' ELSE branch_code END AS branch_code,
           SUM(interest_income)     AS interest_income,
           SUM(interest_expense)    AS interest_expense,
           SUM(net_interest_income) AS net_interest_income,
           SUM(operating_income)    AS operating_income,
           SUM(operating_expenses)  AS operating_expenses,
           SUM(impairment)          AS impairment,
           SUM(profit_before_tax)   AS profit_before_tax,
           SUM(earning_assets)      AS earning_assets,
           SUM(loans)               AS loans,
           SUM(deposits)            AS deposits
    FROM rpt.v_branch_month
    GROUP BY GROUPING SETS ((scenario, month_start, branch_code), (scenario, month_start))
)
SELECT m.*,
       CAST(m.net_interest_income * 12 / NULLIF(m.earning_assets, 0) AS DECIMAL(9, 6)) AS net_interest_margin,
       CAST(m.interest_income * 12 / NULLIF(m.earning_assets, 0) AS DECIMAL(9, 6))     AS yield_on_earning_assets,
       CAST(m.interest_expense * 12 / NULLIF(m.deposits, 0) AS DECIMAL(9, 6))          AS cost_of_deposits,
       CAST(m.operating_expenses / NULLIF(m.operating_income, 0) AS DECIMAL(9, 6))     AS cost_to_income_ratio,
       CAST(m.impairment * 12 / NULLIF(m.loans, 0) AS DECIMAL(9, 6))                   AS cost_of_risk
FROM monthly AS m;
GO

/*
    Actual vs budget per branch, month and P&L line.
    Variance = actual - budget. Whether a variance is favourable depends on the
    line: more income is good, more cost is bad.
*/
CREATE OR ALTER VIEW rpt.v_budget_variance
AS
WITH unpivoted AS
(
    SELECT m.scenario, m.branch_code, m.month_start, line.line_name, line.line_order, line.higher_is_better, line.amount
    FROM rpt.v_branch_month AS m
    CROSS APPLY (VALUES
        ('Interest income', 1, 1, m.interest_income),
        ('Interest expense', 2, 0, m.interest_expense),
        ('Net interest income', 3, 1, m.net_interest_income),
        ('Non-interest income', 4, 1, m.non_interest_income),
        ('Operating income', 5, 1, m.operating_income),
        ('Staff costs', 6, 0, m.staff_costs),
        ('Premises', 7, 0, m.premises_costs),
        ('Technology', 8, 0, m.technology_costs),
        ('Marketing', 9, 0, m.marketing_costs),
        ('Other operating expenses', 10, 0, m.other_operating_expenses),
        ('Operating expenses', 11, 0, m.operating_expenses),
        ('Impairment', 12, 0, m.impairment),
        ('Profit before tax', 13, 1, m.profit_before_tax)
    ) AS line (line_name, line_order, higher_is_better, amount)
)
SELECT a.branch_code,
       a.month_start,
       a.line_name,
       a.line_order,
       CAST(a.higher_is_better AS BIT) AS higher_is_better,
       a.amount AS actual,
       b.amount AS budget,
       a.amount - b.amount AS variance,
       CAST((a.amount - b.amount) / NULLIF(ABS(b.amount), 0) AS DECIMAL(9, 6)) AS variance_pct,
       CAST(CASE WHEN a.higher_is_better = 1 AND a.amount >= b.amount THEN 1
                 WHEN a.higher_is_better = 0 AND a.amount <= b.amount THEN 1
                 ELSE 0 END AS BIT) AS is_favourable
FROM unpivoted AS a
JOIN unpivoted AS b
  ON b.scenario = 'Budget' AND b.branch_code = a.branch_code
 AND b.month_start = a.month_start AND b.line_name = a.line_name
WHERE a.scenario = 'Actual';
GO
