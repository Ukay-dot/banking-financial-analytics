# Banking Financial Performance Analytics

[![CI](https://github.com/Ukay-dot/banking-financial-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/Ukay-dot/banking-financial-analytics/actions/workflows/ci.yml)

Management reporting for a fictional eight-branch retail bank: branch profitability against
budget, net interest margin, cost-to-income and credit cost, from a monthly general ledger.
It's built as a SQL Server star schema with tested KPI views, SQL analysis that answers
management's questions, and a Power BI model with documented DAX measures.

All data is **synthetic**, produced by a seeded generator in this repository. No real bank,
customer or employer data is used.

---

## Business problem

The bank missed its 2025 profit plan. Executive management, finance and branch managers need
to know:

1. Which branches missed their profit budget, and by how much?
2. What drove the shortfall: income, funding cost, operating costs or credit losses?
3. Why did the net interest margin move during the year?
4. Which branches are inefficient, and is that a cost problem or a scale problem?
5. Where did costs overrun budget, and when did it start?
6. Where is the balance sheet growing, and is credit quality deteriorating?

## What this project demonstrates

| Skill | Where |
|---|---|
| Financial KPI definitions used in banking (NIM, cost-to-income, cost of risk, loan-to-deposit) | [`sql/02_kpi_views.sql`](sql/02_kpi_views.sql) |
| Star schema for a GL: flows vs month-end balances, actual and budget at the same grain | [`sql/01_tables.sql`](sql/01_tables.sql) |
| Budget variance with favourable/unfavourable logic and a profit bridge | [`analysis/02_profit_bridge.sql`](analysis/02_profit_bridge.sql) |
| `GROUPING SETS` / `ROLLUP`, conditional aggregation, `CROSS APPLY (VALUES …)` unpivot, window functions | throughout `sql/` and `analysis/` |
| Power Query and DAX: one fact table with a scenario column, time intelligence, average balances | [`powerbi/`](powerbi/) |
| Testing analytical logic: hand-worked expected values, an independent pandas cross-check, CI | [`tests/`](tests/) |

## Dataset

[`generator/generate_data.py`](generator/generate_data.py) produces a monthly general ledger for
January 2024 to December 2025:

| File | Content | Rows |
|---|---|---:|
| `dim_branch.csv` | 8 branches in 5 regions | 8 |
| `dim_gl_account.csv` | Chart of accounts mapped to P&L and balance-sheet lines | 23 |
| `dim_date.csv` | Daily calendar (Power BI date table) | 731 |
| `fact_gl_actual.csv` | Actual amount per month, branch and GL account | 4,416 |
| `fact_budget.csv` | Budget at the same grain | 4,416 |

P&L accounts hold the month's flow; balance-sheet accounts hold the month-end balance.

**The patterns in the data were put there on purpose.** Because the data is synthetic, any
"finding" exists only because the generator created it. The six planted scenarios (deposit
repricing, a lease renewal, an IT project, fast deposit growth, an under-scaled branch and a
credit deterioration) are listed in
[`data/planted_scenarios.json`](data/planted_scenarios.json). What this project shows is the
method: the KPI logic and queries find and measure each scenario correctly, and
[`tests/test_planted_scenarios.py`](tests/test_planted_scenarios.py) checks that they do.

## Methodology

```mermaid
flowchart LR
    G[Seeded generator] --> CSV[(CSV files)]
    CSV -->|BULK INSERT, constraints checked| DW[(SQL Server<br/>star schema)]
    DW --> V[KPI views<br/>rpt.v_*]
    V --> Q[Analysis queries<br/>analysis/*.sql]
    Q --> R[docs/analysis_results.md<br/>generated]
    CSV -->|Power Query| PBI[Power BI model<br/>+ DAX measures]
    R -.->|reference values| PBI
    V -.->|same definitions| PBI
```

1. **Model.** A star schema with one fact table each for actual and budget, at the same grain
   (month × branch × GL account). Foreign keys and checks are enforced on load.
2. **Define the KPIs once.** Every measure is defined in the SQL views, documented at the top of
   [`sql/02_kpi_views.sql`](sql/02_kpi_views.sql):

   | KPI | Definition |
   |---|---|
   | Net interest margin | Net interest income, annualised ÷ average month-end earning assets (loans + treasury) |
   | Cost-to-income ratio | Operating expenses ÷ (net interest income + fees + other income) |
   | Cost of risk | Impairment charge, annualised ÷ average month-end loans |
   | Loan-to-deposit ratio | Closing loans ÷ closing deposits |

   Balances are averaged, never summed across months. Bank-level ratios are recomputed from
   bank totals, never averaged across branches.
3. **Analyse.** Each question above has one query in [`analysis/`](analysis/).
   `python -m bankfin.analysis` runs them all and writes
   [`docs/analysis_results.md`](docs/analysis_results.md), so every number below traces back
   to a query.
4. **Visualise.** The Power BI model implements the same definitions in DAX
   ([`powerbi/measures.dax`](powerbi/measures.dax)), and its output is checked against the
   generated results ([`powerbi/BUILD_GUIDE.md`](powerbi/BUILD_GUIDE.md)).

## Results

### 1. The bank missed its 2025 profit budget by 26.7%, and every branch missed

Profit before tax was **13.81m against a budget of 18.85m (−5.04m)**. Riverside (−39%) and
Harbour Road (−39%) missed by the largest share. Airport Plaza was budgeted to lose money,
and lost 0.29m more than planned.

### 2. The squeeze on net interest income explains three-quarters of the shortfall

| Line | Impact on profit vs budget |
|---|---:|
| Interest income | +5.71m |
| Interest expense | **−9.59m** |
| Non-interest income | +0.20m |
| Technology | −0.50m |
| Impairment | −0.43m |
| Premises | −0.41m |
| Staff, marketing, other | −0.04m |
| **Profit before tax** | **−5.04m** |

Net interest income was 3.88m below budget (77% of the shortfall): interest expense ran 32%
over budget, and higher interest income only partly offset it. Cost overruns and impairment
(−1.37m), partly offset by higher fee income (+0.20m), account for the remaining 1.16m.

### 3. The margin was squeezed for five months because deposits repriced before loans

| | Jan 2025 | Jun 2025 | Dec 2025 |
|---|---:|---:|---:|
| Yield on earning assets | 10.45% | 10.77% | 11.75% |
| Cost of deposits | 3.50% | 4.92% | 4.91% |
| Net interest margin | 6.94% | **5.85%** | 6.84% |

Deposit costs rose from February to June while loan yields only moved from August to
October. The margin recovered once loans repriced, but the lag cost about a percentage point
of margin at its worst. The budget assumed flat rates (NIM ~6.96%).

### 4. Airport Plaza is a scale problem, not a cost-control problem

| Branch | Cost-to-income | Operating cost ÷ earning assets | PBT |
|---|---:|---:|---:|
| Airport Plaza | **109.4%** | 8.81% | −0.78m |
| University Park | 75.6% | 5.83% | 0.77m |
| Harbour Road | 72.4% | 5.94% | 1.51m |
| City Centre (best) | 60.7% | 4.97% | 4.36m |
| Bank | 68.5% | 5.63% | 13.81m |

Airport Plaza's operating costs were only 1.3% over budget. Its earning assets are a quarter of City
Centre's, but its fixed costs (staff, premium rent) are not proportionally smaller.

### 5. Two cost overruns had clear start dates

- **Harbour Road premises:** about +47k a month from **April 2025** (+0.42m, +45% for the year),
  consistent with a lease renewal that was not in the budget.
- **Technology, all branches:** about +165k a month in **July to September 2025** only, then
  back on budget: a one-off cost.
- **Riverside impairment:** +0.54m (+51%) for the year, nearly all from **July 2025** onward.

### 6. University Park is gathering deposits it is not lending

University Park grew deposits **31% against a 15% budget**, and its loan-to-deposit ratio
fell to **55%** (bank: 67%). Riverside's **cost of risk doubled** from 1.37% in the first half
of 2025 to 2.74% in the second (other branches: 0.93×–1.04×).

## Recommendations

These follow from the analysis of this synthetic bank, written as they would be for its
management team.

1. **Fix the repricing lag (worth up to ~1 pt of NIM).** Asset-liability management should
   reprice loans together with deposits, or set the budget's rate assumptions from the
   forward curve, so a deposit-rate rise is never a five-month surprise.
2. **Decide Airport Plaza's operating model.** At 109% cost-to-income it needs either about
   0.8m more operating income to break even, or a lower-cost format (for example, a smaller digital-assisted
   outlet). More cost control at the current scale will not close the gap.
3. **Put credit review on Riverside's SME book now.** A doubling in cost of risk within six
   months calls for a portfolio review before it spreads, and for tighter SME origination
   while it runs.
4. **Deploy University Park's surplus deposits.** A 55% loan-to-deposit ratio means expensive
   savings balances are funding low-yield treasury placements. Branch lending targets, or
   lower savings rates, would improve its margin.
5. **Budget for known events.** The Harbour Road lease renewal and the Q3 IT project were
   foreseeable. A budget-review checklist for contracts and projects would have caught both.

## Power BI dashboard

The report has five pages, each answering one of the questions above. It is specified in
[`powerbi/BUILD_GUIDE.md`](powerbi/BUILD_GUIDE.md), with DAX in
[`powerbi/measures.dax`](powerbi/measures.dax) and a colour-blind-safe theme in
[`powerbi/theme.json`](powerbi/theme.json). Its measures are checked against the SQL results
before use.

*Screenshots will be added in [`docs/screenshots/`](docs/screenshots/) when the report is built.*

## Testing and validation

```
22 passed
```

| Test file | What it proves |
|---|---|
| `test_kpi_logic.py` | On a hand-made dataset, every KPI equals a value worked out by hand (shown in the file); ratios with a zero denominator return NULL; bank ratios are recomputed, not averaged; variance direction is right for income and cost lines |
| `test_full_data.py` | On the full dataset, NII, PBT, NIM, cost-to-income and cost of risk for every branch and year match an independent pandas calculation; every CSV row loads; the profit bridge sums to the profit variance; bank totals equal the sum of branches |
| `test_planted_scenarios.py` | Each planted scenario is detected where it is, and not where it is not |
| `test_generator.py` | The committed data is exactly reproducible from the seed |

The suite was checked by deliberately breaking the cost definition (counting impairment as an
operating expense): five tests failed.

The DAX measures are validated separately in Power BI against the reference values in
`docs/analysis_results.md` (see the build guide).

## How to run

Requirements: Docker and Python 3.10+. (Power BI Desktop needs only the CSV files.)

Start SQL Server 2022 in a container:

```bash
docker compose up -d --wait
```

Install the Python dependencies:

```bash
pip install -r requirements.txt
```

Create the database and load the CSV files:

```bash
python -m bankfin.deploy --recreate
```

Run the analysis and regenerate `docs/analysis_results.md`:

```bash
python -m bankfin.analysis
```

Run the tests:

```bash
python -m pytest
```

## Repository structure

```
├── data/                  CSV files (also the Power BI source) + planted_scenarios.json
├── generator/             synthetic data generator (Python)
├── sql/                   tables, load procedure, KPI views
├── analysis/              one query per business question
├── powerbi/               DAX measures, theme, build guide
├── bankfin/               deploy and analysis commands (Python)
├── tests/                 pytest suite and hand-made fixture
└── docs/                  generated results, screenshots
```

## Limitations

- The data is synthetic, and the findings come from planted scenarios (see *Dataset*).
- There is no funds-transfer pricing. Branch NIM uses branch balances directly; a real bank
  would charge or credit branches for the funds they use or provide.
- Operating costs are branch-direct only; there is no head-office cost allocation.
- Impairment is a single charge line, not a full expected-credit-loss model.

---

Part of my [data analytics portfolio](https://github.com/Ukay-dot). See also
[SQL Data Engineering & ETL](https://github.com/Ukay-dot/sql-data-engineering).
