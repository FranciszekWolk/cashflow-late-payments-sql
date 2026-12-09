# Cashflow & Late Payments Analysis

**A SQL portfolio project for accounts receivable and collection prioritization.**

> **Synthetic case study:** all 1,800 invoices and 60 customers are fictional, generated locally with a fixed seed. The results demonstrate analytical methods; they describe no real business and claim no measured financial improvement.

The management question: **“We have sales, but where is the cash? Who pays late, how late, and which balances should we follow up first?”**

This project turns invoice records into an auditable receivables snapshot, an aging breakdown and a customer collection queue. SQL does the analytical work; Python generates the sample data, loads SQLite and exports results. No paid services or database server are required.

## Snapshot findings

As of **December 31, 2025**, in this simulated USD portfolio:

| Metric | Result |
|---|---:|
| Invoice value billed | $22,551,488.68 |
| Cash received against those invoices | $17,791,674.44 |
| Open receivables | $4,759,814.24 |
| Overdue receivables | **$2,929,543.31** |
| Overdue invoices | 249 |
| Late-payment rate among settled invoices | 36.7% |
| Share of overdue value held by the first five customers | 20.0% |

The collection queue starts with **Customer 009**, with **$142,582.76** overdue. The first five accounts represent **$586,010.03**, making them a manageable starting list for balance validation and customer follow-up. This is an operational ordering, not a default prediction.

**A useful distinction:** $6,469,566.77 of invoice value was paid late but has already been collected. Adding that amount to current overdue receivables would overstate the present collection problem.

![Open receivables by aging bucket; values in USD, synthetic snapshot at December 31, 2025.](assets/receivables_aging.png)

## Business questions and SQL

| Question | Implementation |
|---|---|
| Which invoices were on time, late or unpaid at the snapshot? | [`01_invoice_metrics.sql`](sql/01_invoice_metrics.sql): `CASE`, cutoff date, date arithmetic |
| How much was historically paid late, and how much remains overdue? | [`02_portfolio_summary.sql`](sql/02_portfolio_summary.sql): conditional aggregation, explicit denominators |
| How is billed value distributed across payment statuses? | [`03_payment_status.sql`](sql/03_payment_status.sql): grouped totals, window denominator |
| How old are the outstanding balances? | [`04_receivables_aging.sql`](sql/04_receivables_aging.sql): aging buckets |
| Which customers should the AR team review first? | [`05_customer_priority.sql`](sql/05_customer_priority.sql): CTEs, `LEFT JOIN`, `ROW_NUMBER`, cumulative share |
| When did billing and collection actually happen? | [`06_monthly_cashflow.sql`](sql/06_monthly_cashflow.sql): recursive calendar CTE, payment-month aggregation, running AR balance |

![Ten customers with the largest outstanding overdue balances, ordered by collection priority.](assets/top_overdue_customers.png)

## Run locally

Requires **Python 3.11+** with SQLite **3.25+** (window functions). Run commands from the repository root. Analysis and tests use only the Python standard library.

```bash
python scripts/run_analysis.py
python -m unittest discover -s tests -v
```

This loads the checked-in CSVs, validates their schema, dates and integrity, executes the SQL files, and writes:

- `results/*.csv` — five analytical exports, keeping financial amounts in integer cents;
- [`results/findings.md`](results/findings.md) — a generated business readout;
- [`results/run_manifest.json`](results/run_manifest.json) — snapshot, row counts and source/SQL SHA-256 hashes;
- `build/cashflow.sqlite` — a queryable local database, excluded from Git.

To regenerate the fictional data and figures:

```bash
python scripts/generate_data.py
python scripts/run_analysis.py
python -m pip install -r requirements.txt
python scripts/plot_results.py
python -m unittest discover -s tests -v
```

An earlier snapshot can be explored without overwriting the published CSV exports:

```bash
python scripts/run_analysis.py --as-of 2025-09-30 --output-dir build/snapshot-2025-09-30
```

The source snapshot ends on December 31, 2025; the runner rejects later dates. Earlier snapshots ignore invoices not yet issued and payments not yet received. The generated database always reflects the latest run. The PNG script intentionally uses the default `results/` exports.

## Data model

```mermaid
erDiagram
    CUSTOMERS ||--o{ INVOICES : receives
    CUSTOMERS {
        text customer_id PK
        text customer_name
        text segment
        integer payment_terms_days
    }
    INVOICES {
        text invoice_id PK
        text customer_id FK
        text invoice_date
        text due_date
        text payment_date "nullable"
        integer invoice_amount_cents
    }
```

One invoice is one row. A customer can have many invoices. Customer-level metrics are aggregated before the customer join to prevent duplication. [`docs/data_dictionary.md`](docs/data_dictionary.md) describes the source and derived fields.

## Analytical choices

- **Two views of payment behavior:** `on_time / late / unpaid` for the original question; `paid_on_time / paid_late / open_overdue / open_not_due` for current AR action.
- **Reproducible cutoff:** all statuses use an explicit snapshot date, never the machine's current date. An unpaid invoice due on the snapshot date is not overdue yet.
- **Exact monetary totals:** amounts are integer cents. Conversion to dollars happens only for display. Undefined rates remain `NULL` rather than becoming zero.
- **Clear prioritization:** highest overdue balance first, then oldest overdue age, then customer ID. No arbitrary “AI risk score.”
- **Calendar-based receipts:** collection belongs to the payment month, rather than the issue month. Zero-activity months remain visible.

![Monthly billed value and receipts by their actual issue and payment months; synthetic 2025 data.](assets/monthly_billing_collections.png)

## Checks and limitations

The test suite checks hand-calculated balances, exact due-date boundaries, leap-year arithmetic, aging boundaries, future payment exclusion, future invoice exclusion, empty snapshots, zero denominators, duplicate IDs, foreign keys, invalid amounts/dates, seeded data reproduction and consistency with checked-in results. A GitHub Actions workflow runs the analysis and tests on Python 3.11 and 3.13.

The model assumes **one currency, full settlement in one payment, no credits or write-offs and zero opening receivables**. It has no expenses, bank balances, disputes or promises to pay. Billed invoice value is not a revenue-recognition measure. This is an AR and collection case study, not a complete cash flow statement or credit underwriting model. Synthetic patterns were created by the generator; they are not discoveries about real-world customer behavior.

See [`docs/methodology.md`](docs/methodology.md) for formulas, population definitions and the simulation design, and [`results/findings.md`](results/findings.md) for the full readout.

## Repository map

```text
data/        Synthetic customers and invoices, ready to query
sql/         Schema, invoice view and five analytical queries
scripts/     Data generation, SQLite runner and optional PNG rendering
tests/       Hand-calculated fixtures and reproducibility checks
results/     Committed CSV outputs, manifest and generated findings
assets/      Figures rendered from those CSV outputs
docs/        Data dictionary and methodology
```

## What this project demonstrates

Business framing, SQL classification and aggregation, CTEs, joins, window functions, temporal logic, receivables reconciliation, transparent metric design, reproducibility and communication of limitations.

**Data provenance:** independently generated fictional records; no personal, employer or external dataset records are included. Code, generated data and figures are provided under the [MIT License](LICENSE).
