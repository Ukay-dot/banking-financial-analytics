"""Generate a synthetic monthly general ledger and budget for a fictional retail bank.

Output (in data/), shaped as a finance team would extract it from a GL system and
ready to import into Power BI or SQL Server:

* dim_branch.csv      - 8 branches
* dim_gl_account.csv  - chart of accounts mapped to P&L and balance-sheet lines
* dim_date.csv        - daily calendar for 2024-2025 (Power BI date table)
* fact_gl_actual.csv  - monthly actuals per branch and GL account
* fact_budget.csv     - monthly budget per branch and GL account

Amounts are in a single reporting currency. Income, expenses and balances are all
stored as positive numbers; the P&L line on the GL account says how they combine.

Planted scenarios
-----------------
The data is synthetic, so the "findings" of the analysis exist because they were
put there. They are listed openly in PLANTED_SCENARIOS below and written to
data/planted_scenarios.json. The point of the project is the method: the SQL and
DAX must detect and measure them correctly, and the tests check that they do.

Run from the repository root:

    python generator/generate_data.py
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
FIRST_MONTH = date(2024, 1, 1)
N_MONTHS = 24

PLANTED_SCENARIOS = [
    {"id": "deposit_repricing", "branch": "all",
     "description": "Deposit rates rise in steps from Feb to Jun 2025 (term +3.0 pts, savings +1.5 pts, "
                    "treasury yield +1.0 pt). Loan yields only follow from Aug to Oct 2025 (+1.5 pts). "
                    "The budget assumed flat rates."},
    {"id": "lease_renewal", "branch": "BR002",
     "description": "Harbour Road rent rises 60% from Apr 2025. Not budgeted."},
    {"id": "it_project", "branch": "all",
     "description": "Technology costs are 50% above normal in Jul-Sep 2025. Not budgeted."},
    {"id": "deposit_growth", "branch": "BR008",
     "description": "University Park savings deposits grow 4% a month in 2025 against a budget of 1.5%."},
    {"id": "small_branch", "branch": "BR007",
     "description": "Airport Plaza has a fraction of other branches' business but similar fixed costs "
                    "and a rent premium."},
    {"id": "credit_deterioration", "branch": "BR004",
     "description": "Riverside SME loan impairment rate triples from Jul 2025. Not budgeted."},
]

GL_ACCOUNTS = [
    # code, name, statement, line, line_order
    ("1010", "Loans - personal", "BS", "Loans", 1),
    ("1020", "Loans - SME", "BS", "Loans", 1),
    ("1110", "Treasury placements", "BS", "Treasury assets", 2),
    ("2010", "Deposits - current accounts", "BS", "Deposits", 3),
    ("2020", "Deposits - savings", "BS", "Deposits", 3),
    ("2030", "Deposits - term", "BS", "Deposits", 3),
    ("4010", "Interest income - loans", "PL", "Interest income", 1),
    ("4020", "Interest income - treasury", "PL", "Interest income", 1),
    ("5010", "Interest expense - current accounts", "PL", "Interest expense", 2),
    ("5020", "Interest expense - savings", "PL", "Interest expense", 2),
    ("5030", "Interest expense - term deposits", "PL", "Interest expense", 2),
    ("4110", "Account maintenance fees", "PL", "Fee and commission income", 3),
    ("4120", "Card and e-channel fees", "PL", "Fee and commission income", 3),
    ("4130", "Loan processing fees", "PL", "Fee and commission income", 3),
    ("4210", "FX and other income", "PL", "Other operating income", 4),
    ("6010", "Salaries and wages", "PL", "Staff costs", 5),
    ("6020", "Staff benefits", "PL", "Staff costs", 5),
    ("6110", "Rent and lease", "PL", "Premises", 6),
    ("6120", "Utilities and maintenance", "PL", "Premises", 6),
    ("6210", "IT systems and licences", "PL", "Technology", 7),
    ("6310", "Marketing", "PL", "Marketing", 8),
    ("6410", "Administration and other", "PL", "Other operating expenses", 9),
    ("7010", "Loan impairment charge", "PL", "Impairment", 10),
]

# Which P&L lines are income and which are expense, for the dim table.
LINE_TYPE = {
    "Interest income": "Income", "Fee and commission income": "Income", "Other operating income": "Income",
    "Interest expense": "Interest expense",
    "Staff costs": "Operating expense", "Premises": "Operating expense", "Technology": "Operating expense",
    "Marketing": "Operating expense", "Other operating expenses": "Operating expense",
    "Impairment": "Impairment",
    "Loans": "Asset", "Treasury assets": "Asset", "Deposits": "Liability",
}


@dataclass(frozen=True)
class Branch:
    code: str
    name: str
    region: str
    opened: str
    scale: float          # relative size of the balance sheet
    rent: float           # monthly rent
    loan_growth: float    # monthly
    deposit_growth: float


BRANCHES = [
    Branch("BR001", "City Centre", "Central", "2005-03-14", 1.80, 95_000, 0.010, 0.009),
    Branch("BR002", "Harbour Road", "South", "2008-07-01", 1.10, 60_000, 0.008, 0.008),
    Branch("BR003", "Northgate", "North", "2010-11-22", 1.00, 48_000, 0.009, 0.008),
    Branch("BR004", "Riverside", "East", "2012-04-09", 1.00, 45_000, 0.012, 0.007),
    Branch("BR005", "Market Square", "Central", "2014-09-15", 1.30, 70_000, 0.010, 0.010),
    Branch("BR006", "Westfield", "West", "2016-02-01", 0.90, 42_000, 0.009, 0.009),
    Branch("BR007", "Airport Plaza", "South", "2019-06-17", 0.45, 60_000, 0.006, 0.006),
    Branch("BR008", "University Park", "North", "2021-10-04", 0.60, 38_000, 0.011, 0.012),
]

# Base balances for a branch of scale 1.0.
BASE_BALANCES = {"1010": 38e6, "1020": 22e6, "2010": 30e6, "2020": 34e6, "2030": 26e6}

# Annual rates before the 2025 repricing.
BASE_RATES = {"1010": 0.125, "1020": 0.115, "1110": 0.070, "2010": 0.005, "2020": 0.035, "2030": 0.070}


def month_starts() -> list[date]:
    months, current = [], FIRST_MONTH
    for _ in range(N_MONTHS):
        months.append(current)
        current = date(current.year + current.month // 12, current.month % 12 + 1, 1)
    return months


def step(month: date, start: date, end: date, total: float) -> float:
    """A rate change of `total` phased in evenly from `start` to `end` (inclusive)."""
    if month < start:
        return 0.0
    months_total = (end.year - start.year) * 12 + end.month - start.month + 1
    months_in = min((month.year - start.year) * 12 + month.month - start.month + 1, months_total)
    return total * months_in / months_total


def rates_for(month: date, repricing: bool) -> dict[str, float]:
    rates = dict(BASE_RATES)
    if repricing:
        rates["2030"] += step(month, date(2025, 2, 1), date(2025, 6, 1), 0.030)
        rates["2020"] += step(month, date(2025, 2, 1), date(2025, 6, 1), 0.015)
        rates["1110"] += step(month, date(2025, 2, 1), date(2025, 6, 1), 0.010)
        rates["1010"] += step(month, date(2025, 8, 1), date(2025, 10, 1), 0.015)
        rates["1020"] += step(month, date(2025, 8, 1), date(2025, 10, 1), 0.015)
    return rates


def simulate(branch: Branch, months: list[date], actual: bool, rng: random.Random) -> list[tuple]:
    """Return (month, branch_code, gl_code, amount) rows for one branch.

    actual=False produces the budget: planned growth, flat rates, no shocks, no noise.
    """
    def noise(spread: float = 0.03) -> float:
        return rng.gauss(1.0, spread) if actual else 1.0

    rows = []
    balances = {gl: base * branch.scale for gl, base in BASE_BALANCES.items()}
    drift = {gl: 1.0 for gl in balances}  # slow random walk on actual balances
    previous_loans = balances["1010"] + balances["1020"]
    staff_base = 250_000 * (0.25 + 0.75 * branch.scale)

    for month in months:
        in_2025 = month.year == 2025
        rates = rates_for(month, repricing=actual)

        # --- balance sheet (month-end) --------------------------------------------
        for gl in balances:
            growth = branch.loan_growth if gl.startswith("10") else branch.deposit_growth
            if gl == "2020" and branch.code == "BR008" and in_2025:
                growth = 0.04 if actual else 0.015
            balances[gl] *= 1 + growth
            if actual:
                drift[gl] *= rng.gauss(1.0, 0.006)
        month_end = {gl: balances[gl] * drift[gl] for gl in balances}
        loans = month_end["1010"] + month_end["1020"]
        deposits = month_end["2010"] + month_end["2020"] + month_end["2030"]
        month_end["1110"] = max(deposits - loans, 0) * 0.85 + deposits * 0.05

        # --- interest ------------------------------------------------------------------
        interest = {
            "4010": month_end["1010"] * rates["1010"] / 12 + month_end["1020"] * rates["1020"] / 12,
            "4020": month_end["1110"] * rates["1110"] / 12,
            "5010": month_end["2010"] * rates["2010"] / 12,
            "5020": month_end["2020"] * rates["2020"] / 12,
            "5030": month_end["2030"] * rates["2030"] / 12,
        }

        # --- fees and other income -----------------------------------------------------
        december_lift = 1.25 if month.month == 12 else 1.0
        new_lending = max(loans - previous_loans, 0)
        previous_loans = loans
        income = {
            "4110": month_end["2010"] * 0.0016 * noise(),
            "4120": (month_end["2010"] + month_end["2020"]) * 0.0009 * december_lift * noise(),
            "4130": new_lending * 0.015 * noise(0.1),
            "4210": 18_000 * branch.scale * noise(0.1),
        }

        # --- operating expenses ------------------------------------------------------
        salaries = staff_base * (1.08 if in_2025 else 1.0) * noise(0.01)
        rent = branch.rent * (1.6 if actual and branch.code == "BR002" and month >= date(2025, 4, 1) else 1.0)
        it_shock = 1.5 if actual and date(2025, 7, 1) <= month <= date(2025, 9, 1) else 1.0
        marketing_season = 1.8 if month.month in (1, 9) else 1.0
        expenses = {
            "6010": salaries,
            "6020": salaries * 0.25,
            "6110": rent,
            "6120": rent * 0.30 * (1.15 if month.month in (1, 2, 7, 8) else 1.0) * noise(0.05),
            "6210": (22_000 + 18_000 * branch.scale) * (1.04 if in_2025 else 1.0) * it_shock * noise(0.02),
            "6310": 12_000 * branch.scale * marketing_season * noise(0.08),
            "6410": salaries * 0.10 * noise(0.05),
        }

        # --- impairment ----------------------------------------------------------------
        sme_rate = 0.018
        if actual and branch.code == "BR004" and month >= date(2025, 7, 1):
            sme_rate *= 3
        impairment = (month_end["1010"] * 0.012 + month_end["1020"] * sme_rate) / 12 * noise(0.1)

        for gl, amount in {**month_end, **interest, **income, **expenses, "7010": impairment}.items():
            rows.append((month, branch.code, gl, round(amount, 2)))
    return rows


def write_csv(path: Path, header: list[str], rows: list) -> None:
    with open(path, "w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=2025)
    parser.add_argument("--output", type=Path, default=REPO_ROOT / "data")
    args = parser.parse_args()
    out: Path = args.output
    out.mkdir(parents=True, exist_ok=True)

    rng = random.Random(args.seed)
    months = month_starts()
    actual_rows, budget_rows = [], []
    for branch in BRANCHES:
        actual_rows += simulate(branch, months, actual=True, rng=rng)
        budget_rows += simulate(branch, months, actual=False, rng=rng)

    write_csv(out / "dim_branch.csv", ["branch_code", "branch_name", "region", "opened_date"],
              [(b.code, b.name, b.region, b.opened) for b in BRANCHES])
    write_csv(out / "dim_gl_account.csv",
              ["gl_account_code", "gl_account_name", "statement", "report_line", "line_type", "line_order"],
              [(code, name, stmt, line, LINE_TYPE[line], order) for code, name, stmt, line, order in GL_ACCOUNTS])
    days = [months[0] + timedelta(days=i) for i in range((date(2025, 12, 31) - months[0]).days + 1)]
    write_csv(out / "dim_date.csv", ["date", "year", "quarter", "month_number", "month_name", "year_month",
                                     "month_start"],
              [(d.isoformat(), d.year, f"Q{(d.month - 1) // 3 + 1}", d.month, d.strftime("%b"),
                d.strftime("%Y-%m"), d.replace(day=1).isoformat()) for d in days])
    header = ["month_start", "branch_code", "gl_account_code", "amount"]
    write_csv(out / "fact_gl_actual.csv", header, [(m.isoformat(), b, g, f"{a:.2f}") for m, b, g, a in actual_rows])
    write_csv(out / "fact_budget.csv", header, [(m.isoformat(), b, g, f"{a:.2f}") for m, b, g, a in budget_rows])

    (out / "planted_scenarios.json").write_text(json.dumps(
        {"note": "Scenarios deliberately built into the synthetic data.", "scenarios": PLANTED_SCENARIOS},
        indent=2) + "\n")
    print(f"wrote {len(actual_rows)} actual and {len(budget_rows)} budget rows to {out}")


if __name__ == "__main__":
    main()
