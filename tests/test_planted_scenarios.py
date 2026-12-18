"""The analysis queries detect each scenario planted in the synthetic data.

The generator documents these scenarios (data/planted_scenarios.json). These tests
show the SQL finds them where they are, and not where they are not.
"""

from __future__ import annotations

from bankfin.analysis import ANALYSIS_DIR
from bankfin.db import query


def run(conn, name: str) -> list[dict]:
    return query(conn, (ANALYSIS_DIR / name).read_text())


def test_margin_squeezed_while_deposits_reprice_then_recovers(full_database):
    months = run(full_database, "03_margin_trend.sql")
    nim = {r["month"].month: float(r["nim_pct"]) for r in months}
    trough = min(nim, key=nim.get)
    assert trough in (6, 7), "trough after deposit repricing (Feb-Jun) and before loan repricing (Aug-Oct)"
    assert nim[1] - nim[trough] > 0.008 and nim[12] - nim[trough] > 0.008


def test_lease_renewal_shows_from_april_at_harbour_road(full_database):
    months = {r["month"].month: float(r["harbour_road_premises"]) for r in run(full_database, "06_overrun_timing.sql")}
    assert all(abs(months[m]) < 5_000 for m in (1, 2, 3))
    assert all(months[m] > 30_000 for m in range(4, 13))


def test_it_overrun_is_confined_to_the_third_quarter(full_database):
    months = {r["month"].month: float(r["bank_technology"]) for r in run(full_database, "06_overrun_timing.sql")}
    assert {m for m, v in months.items() if v > 100_000} == {7, 8, 9}


def test_airport_plaza_is_the_least_efficient_branch(full_database):
    branches = [r for r in run(full_database, "04_cost_to_income.sql") if r["branch"] != "Bank total"]
    assert branches[0]["branch"] == "Airport Plaza"
    assert float(branches[0]["cost_to_income_pct"]) > 1.0
    assert all(float(b["cost_to_income_pct"]) < 0.8 for b in branches[1:])


def test_university_park_deposit_growth_beats_budget(full_database):
    branches = run(full_database, "07_balance_growth.sql")
    top = branches[0]
    assert top["branch"] == "University Park"
    assert float(top["deposit_growth_pct"]) > float(top["deposit_growth_budget_pct"]) + 0.10


def test_credit_deterioration_only_at_riverside(full_database):
    branches = run(full_database, "08_cost_of_risk.sql")
    assert branches[0]["branch"] == "Riverside" and float(branches[0]["h2_vs_h1_multiple"]) > 1.8
    assert all(float(b["h2_vs_h1_multiple"]) < 1.2 for b in branches[1:])
