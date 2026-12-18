"""SQL results on the full dataset agree with an independent pandas calculation."""

from __future__ import annotations

import pandas as pd
import pytest

from bankfin.db import REPO_ROOT, query, scalar

DATA = REPO_ROOT / "data"


@pytest.fixture(scope="module")
def expected_kpis() -> pd.DataFrame:
    """Yearly actual KPIs per branch, computed from the CSV files with pandas only."""
    gl = pd.read_csv(DATA / "dim_gl_account.csv", dtype={"gl_account_code": str})
    facts = pd.read_csv(DATA / "fact_gl_actual.csv", dtype={"gl_account_code": str}).merge(gl, on="gl_account_code")
    facts["year"] = facts["month_start"].str[:4].astype(int)

    def total(lines: list[str], column: str = "report_line") -> pd.Series:
        return facts[facts[column].isin(lines)].groupby(["year", "branch_code"])["amount"].sum()

    def average_balance(lines: list[str]) -> pd.Series:
        monthly = facts[facts["report_line"].isin(lines)].groupby(["year", "branch_code", "month_start"])["amount"].sum()
        return monthly.groupby(level=["year", "branch_code"]).mean()

    nii = total(["Interest income"]) - total(["Interest expense"])
    operating_income = nii + total(["Fee and commission income", "Other operating income"])
    operating_expenses = total(["Operating expense"], "line_type")
    impairment = total(["Impairment"], "line_type")
    return pd.DataFrame({
        "net_interest_income": nii,
        "profit_before_tax": operating_income - operating_expenses - impairment,
        "net_interest_margin": nii / average_balance(["Loans", "Treasury assets"]),
        "cost_to_income_ratio": operating_expenses / operating_income,
        "cost_of_risk": impairment / average_balance(["Loans"]),
    })


def test_yearly_kpis_match_pandas(full_database, expected_kpis):
    rows = query(full_database, "SELECT * FROM rpt.v_kpi_year WHERE scenario = 'Actual' AND branch_code <> 'ALL'")
    assert len(rows) == len(expected_kpis) == 16
    for row in rows:
        expected = expected_kpis.loc[(row["year"], row["branch_code"])]
        assert float(row["net_interest_income"]) == pytest.approx(expected["net_interest_income"], abs=0.01)
        assert float(row["profit_before_tax"]) == pytest.approx(expected["profit_before_tax"], abs=0.01)
        for ratio in ["net_interest_margin", "cost_to_income_ratio", "cost_of_risk"]:
            assert float(row[ratio]) == pytest.approx(expected[ratio], abs=1e-6), (row["branch_code"], ratio)


def test_every_row_loaded(full_database):
    for table, file in [("dw.fact_gl_actual", "fact_gl_actual.csv"), ("dw.fact_budget", "fact_budget.csv")]:
        assert scalar(full_database, f"SELECT COUNT(*) FROM {table}") == len(pd.read_csv(DATA / file))


def test_actual_and_budget_have_the_same_grain(full_database):
    assert scalar(full_database, """
        SELECT COUNT(*) FROM dw.fact_gl_actual AS a
        FULL JOIN dw.fact_budget AS b
          ON b.month_start = a.month_start AND b.branch_code = a.branch_code AND b.gl_account_code = a.gl_account_code
        WHERE a.amount IS NULL OR b.amount IS NULL""") == 0


def test_profit_bridge_adds_up_to_profit_variance(full_database):
    rows = query(full_database, """
        SELECT SUM(CASE WHEN line_name = 'Profit before tax' THEN variance END) AS pbt_variance,
               SUM(CASE WHEN line_name IN ('Interest income', 'Non-interest income') THEN variance
                        WHEN line_name IN ('Interest expense', 'Operating expenses', 'Impairment') THEN -variance
                   END) AS bridge
        FROM rpt.v_budget_variance WHERE YEAR(month_start) = 2025""")[0]
    assert rows["bridge"] == rows["pbt_variance"]


def test_bank_total_equals_sum_of_branches(full_database):
    rows = query(full_database, """
        SELECT scenario, [year],
               SUM(CASE WHEN branch_code = 'ALL' THEN profit_before_tax END) AS bank,
               SUM(CASE WHEN branch_code <> 'ALL' THEN profit_before_tax END) AS branches
        FROM rpt.v_kpi_year GROUP BY scenario, [year]""")
    assert len(rows) == 4 and all(r["bank"] == r["branches"] for r in rows)
