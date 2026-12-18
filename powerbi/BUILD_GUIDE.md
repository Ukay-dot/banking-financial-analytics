# Power BI build guide

How to build the financial performance report in Power BI Desktop from the files in this
repository. You need no database: the report imports the CSV files in [`data/`](../data/).

Budget about 2–3 hours. At the end, the numbers must match
[`docs/analysis_results.md`](../docs/analysis_results.md). That file is generated from the
tested SQL views, so matching it proves the DAX is right.

---

## 1. Import the data

**Get data → Text/CSV**, once for each file in `data/`. Choose **Transform Data** (not Load)
and set these types in Power Query:

| Query | Column | Type |
|---|---|---|
| all | `branch_code`, `gl_account_code` | **Text** (Power Query will guess number for `gl_account_code`; change it) |
| all | `date`, `month_start`, `opened_date` | Date |
| `fact_gl_actual`, `fact_budget` | `amount` | Fixed decimal number |
| `dim_date` | `year`, `month_number` | Whole number |
| `dim_gl_account` | `line_order` | Whole number |

## 2. Combine actual and budget into one fact table

One fact table with a `scenario` column means every measure is written once and works
for both actual and budget. In Power Query: **Home → New Source → Blank Query**, open the
**Advanced Editor**, paste the following and name the query `fact_gl`:

```powerquery
let
    Actual = Table.AddColumn(fact_gl_actual, "scenario", each "Actual", type text),
    Budget = Table.AddColumn(fact_budget, "scenario", each "Budget", type text),
    Combined = Table.Combine({Actual, Budget})
in
    Combined
```

Right-click `fact_gl_actual` and `fact_budget` and untick **Enable load**, so only
`fact_gl` reaches the model. Then **Close & Apply**.

## 3. Model

In Model view, create three relationships, each many-to-one, single direction:

| From (many) | To (one) |
|---|---|
| `fact_gl[month_start]` | `dim_date[date]` |
| `fact_gl[branch_code]` | `dim_branch[branch_code]` |
| `fact_gl[gl_account_code]` | `dim_gl_account[gl_account_code]` |

Then:

- **Mark `dim_date` as a date table** (Table tools → Mark as date table → `date`). The
  year-on-year measures do not work without this.
- Sort `dim_date[month_name]` by `month_number`, and `dim_gl_account[report_line]` by `line_order`.
- Hide the key columns in `fact_gl` and the `amount` column, so report builders use measures.

```
dim_date ──┐
dim_branch ─┼──< fact_gl   (month_start, branch_code, gl_account_code, scenario, amount)
dim_gl_account ┘
```

## 4. Measures

1. Open **DAX query view**, paste the whole of [`measures.dax`](measures.dax) and click **Run**.
2. Check the result grid against the *Reference values* table at the end of
   [`docs/analysis_results.md`](../docs/analysis_results.md). For example, the bank total for 2025 should be:

   | Measure | Expected |
   |---|---:|
   | PBT Actual | 13,809,557 |
   | NIM | 6.46% |
   | Cost to Income | 68.51% |
   | Cost of Risk | 1.49% |
   | Closing Loans | 616,394,301 |

3. If they match, click **Update model with changes** to add the measures.
4. Format the measures: ratios, NIM, growth and variance % as **Percentage, 1 decimal**;
   amounts as **Whole number with thousands separator**. Group them into display folders
   (P&L, Balances, Ratios, Actual vs budget) in the Properties pane.

If a value does not match, the usual causes are a key column left as a number, a missing
relationship, or `dim_date` not marked as a date table.

## 5. Theme

**View → Themes → Browse for themes →** [`theme.json`](theme.json). It applies a
colour-blind-safe palette: Actual is blue and Budget is orange everywhere, and variances
use a blue (helps profit) to red (hurts profit) scale with grey at zero.

## 6. Report pages

Add a **Year** slicer (`dim_date[year]`, single select, default 2025) to every page and sync
it across pages (View → Sync slicers). Keep every chart on **one y-axis**: where two measures
have different units, use two charts.

### Page 1: Executive summary
*Did the bank make its 2025 profit plan, and what moved the result?*

| Visual | Fields | Notes |
|---|---|---|
| Card (new) ×4 | `PBT Actual`, `NIM Actual`, `CIR Actual`, `Cost of Risk Actual` | Reference label: `PBT Budget`, `NIM Budget`, `CIR Budget`. PBT is the largest card. |
| Waterfall | Category `dim_gl_account[report_line]`, Y `Impact on Profit` | The profit bridge: sorted by `line_order`. Increase blue, decrease red, total grey. |
| Line chart | X `dim_date[month_start]`, Y `NIM Actual`, `NIM Budget` | Shows the mid-2025 margin squeeze. |
| Bar chart | Y `dim_branch[branch_name]`, X `PBT Variance` | Sort ascending; bar colour by field value `PBT Variance Colour`. |

*Expect:* PBT 13.8m against a budget of 18.8m. In the bridge, higher interest expense
(−9.6m) outweighs higher interest income (+5.7m).

### Page 2: Branch performance
*Which branches are efficient, and is the problem cost or income?*

| Visual | Fields | Notes |
|---|---|---|
| Matrix | Rows `branch_name`; values `Operating Income Actual`, `Operating Expenses Actual`, `CIR Actual`, `CIR Budget`, `PBT Actual`, `PBT Budget`, `PBT Variance` | Conditional formatting on `PBT Variance`: icons (✔ / ✖) **and** font colour from `PBT Variance Colour`, never colour alone. |
| Scatter | X `Average Earning Assets Actual`, Y `CIR Actual`, Details `branch_name` | One colour; turn on category labels. Airport Plaza sits alone: small book, CIR above 100%. |

### Page 3: Net interest margin
*Why did the margin fall in mid-2025 and recover?*

| Visual | Fields | Notes |
|---|---|---|
| Line chart | X `month_start`; Y `Asset Yield Actual`, `Deposit Cost Actual`, `NIM Actual` | All three are percentages, so one axis. |
| Text box | Short note | "Deposit rates repriced Feb–Jun 2025; loan yields followed Aug–Oct." |
| Matrix | Rows `month_start`; values the three measures | The table view of the chart. |

*Expect:* NIM falls from 6.94% in January to 5.85% in June, then recovers to about 6.85%.

### Page 4: Cost control
*Where and when did costs run over budget?*

| Visual | Fields | Notes |
|---|---|---|
| Slicer | `dim_gl_account[report_line]` | Filter to the cost lines only (visual-level filter: `line_type` = Operating expense or Impairment). |
| Matrix (heatmap) | Rows `branch_name`, columns `month_start`, values `Variance` | Background colour: diverging, minimum blue, centre 0 grey `#efefef`, maximum red. Here a positive variance is an overrun, so red = over budget. |
| Bar chart | Y `report_line`, X `Operating Expenses Variance` | Overrun by cost line. |

*Expect:* select *Premises* and Harbour Road turns red from April 2025. Select *Technology*
and every branch is red in July–September. Select *Impairment* and Riverside is red from July.

### Page 5: Balance sheet and credit risk
*Where is the bank growing, and is credit quality slipping?*

| Visual | Fields | Notes |
|---|---|---|
| Clustered bar | Y `branch_name`; X `Deposit Growth YoY`, `Deposit Growth Budget` | Actual blue, budget orange. |
| Bar chart | Y `branch_name`, X `LDR Actual` | Add a constant line at the bank total (66.7%). |
| Line chart | X `month_start`, Y `Cost of Risk Actual`; branch slicer set to Riverside, plus a second line chart for the bank | Never put all eight branches on one line chart. |

*Expect:* University Park deposits grow 31% against a 15% budget, and its loan-to-deposit
ratio falls to 55%. Riverside's cost of risk doubles in the second half.

## 7. Screenshots and saving

1. Save the report as `powerbi/bank_financial_performance.pbix`. It contains only synthetic data.
2. Export each page as a PNG at full width, named
   `docs/screenshots/01_executive_summary.png`, `02_branch_performance.png`,
   `03_net_interest_margin.png`, `04_cost_control.png`, `05_balance_sheet_risk.png`.
3. Commit them to the project branch (or send them over) and the README will be updated
   to show them.
