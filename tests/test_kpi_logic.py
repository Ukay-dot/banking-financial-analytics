"""Exact KPI results on a hand-made dataset (tests/fixtures/mini).

Branch X1, January and February 2025 (actual):
    loans 1,000,000 then 1,200,000; treasury 200,000; deposits 1,500,000
    interest income 12,000 then 14,000; interest expense 4,000; fees 2,000
    staff 6,000; rent 1,000; impairment 600
Branch X2: staff costs of 1,000 a month and nothing else.
Budget: as actual, except X1 interest income 12,000 in both months, fees 2,500, staff 5,000.

Worked by hand for X1 over the two months:
    NII = 26,000 - 8,000 = 18,000          operating income = 18,000 + 4,000 = 22,000
    operating expenses = 12,000 + 2,000 = 14,000                   PBT = 22,000 - 14,000 - 1,200 = 6,800
    average earning assets = (1,200,000 + 1,400,000) / 2 = 1,300,000
    NIM = 18,000 x 12 / 2 / 1,300,000 = 8.3077%                     CIR = 14,000 / 22,000 = 63.636%
    cost of risk = 1,200 x 12 / 2 / 1,100,000 = 0.6545%             loan-to-deposit = 1,200,000 / 1,500,000 = 80%
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from bankfin.db import query


def kpi(conn, branch: str, scenario: str = "Actual") -> dict:
    return query(conn, "SELECT * FROM rpt.v_kpi_year WHERE branch_code = %s AND scenario = %s AND [year] = 2025",
                 (branch, scenario))[0]


def test_profit_and_loss_lines(mini_database):
    x1 = kpi(mini_database, "X1")
    assert x1["net_interest_income"] == Decimal("18000.00")
    assert x1["operating_income"] == Decimal("22000.00")
    assert x1["operating_expenses"] == Decimal("14000.00")
    assert x1["profit_before_tax"] == Decimal("6800.00")


def test_ratios(mini_database):
    x1 = kpi(mini_database, "X1")
    assert x1["avg_earning_assets"] == Decimal("1300000")
    assert float(x1["net_interest_margin"]) == pytest.approx(18000 * 12 / 2 / 1_300_000, abs=1e-6)
    assert float(x1["cost_to_income_ratio"]) == pytest.approx(14000 / 22000, abs=1e-6)
    assert float(x1["cost_of_risk"]) == pytest.approx(1200 * 12 / 2 / 1_100_000, abs=1e-6)
    assert float(x1["loan_to_deposit_ratio"]) == pytest.approx(0.8, abs=1e-6)


def test_ratios_are_null_not_errors_when_the_denominator_is_zero(mini_database):
    x2 = kpi(mini_database, "X2")
    assert x2["operating_income"] == 0 and x2["cost_to_income_ratio"] is None
    assert x2["net_interest_margin"] is None and x2["loan_to_deposit_ratio"] is None


def test_bank_ratios_are_recomputed_from_totals_not_averaged(mini_database):
    bank = kpi(mini_database, "ALL")
    assert bank["operating_expenses"] == Decimal("16000.00")
    assert bank["profit_before_tax"] == Decimal("4800.00")
    # 16,000 / 22,000, not the average of X1 (63.6%) and X2 (undefined).
    assert float(bank["cost_to_income_ratio"]) == pytest.approx(16000 / 22000, abs=1e-6)


def test_monthly_ratios(mini_database):
    february = query(mini_database, """
        SELECT * FROM rpt.v_kpi_month WHERE scenario = 'Actual' AND branch_code = 'X1' AND month_start = '2025-02-01'""")[0]
    assert float(february["net_interest_margin"]) == pytest.approx(10000 * 12 / 1_400_000, abs=1e-6)
    assert float(february["yield_on_earning_assets"]) == pytest.approx(0.12, abs=1e-6)
    assert float(february["cost_of_deposits"]) == pytest.approx(0.032, abs=1e-6)


@pytest.mark.parametrize("line, variance, favourable", [
    ("Interest income", Decimal("2000.00"), True),        # income above budget
    ("Non-interest income", Decimal("-1000.00"), False),  # income below budget
    ("Staff costs", Decimal("2000.00"), False),           # cost above budget
    ("Premises", Decimal("0.00"), True),                  # on budget
    ("Profit before tax", Decimal("-1000.00"), False),    # 6,800 actual vs 7,800 budget
])
def test_budget_variance_direction(mini_database, line, variance, favourable):
    rows = query(mini_database, """
        SELECT SUM(variance) AS variance, MIN(CAST(is_favourable AS INT)) AS all_favourable
        FROM rpt.v_budget_variance WHERE branch_code = 'X1' AND line_name = %s""", (line,))[0]
    assert rows["variance"] == variance
    assert bool(rows["all_favourable"]) is favourable
