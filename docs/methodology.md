# Methodology and assumptions

## Purpose and scope

The decision is which outstanding customer balances an AR team should review first. Historical lateness provides context, but present overdue balances drive the collection queue. The unit of analysis is a single invoice. The default cutoff is `2025-12-31` at end of day. Money is USD, stored in integer cents.

## Synthetic data design

`scripts/generate_data.py` uses Python's seeded `random.Random(20251231)` with no downloads or external records. It creates 60 generic customers and 150 invoices in each month of 2025 (1,800 total). Face values are randomly drawn from 25,000 to 2,500,000 cents. Customers receive 14, 30, 45 or 60-day terms and a random segment.

Customer-specific simulation probabilities create variation in payment behavior. For each invoice, a random draw determines whether it is unresolved, eventually paid late, or paid by its due date. Late delays are selected from 1, 3, 7, 14, 21, 30, 45, 60 or 90 calendar days; on-time payments may be up to 10 days early. A simulated settlement after December 31 is hidden as `NULL` in the published snapshot. Unresolved invoices may consequently be much older than 90 days. The source does not label permanent defaults.

The profiles are construction parameters, not fitted models or validated risk classes. Segment is illustrative metadata and is not used to manufacture a causal segment comparison. No distribution is calibrated to an industry benchmark. Any observed relationships depend on these simulation choices.

## Status and cutoff rules

Only invoices issued by the cutoff enter the analysis. Only payments received by the cutoff can close them. This avoids future information leaking into earlier snapshots.

1. `payment_date <= cutoff` and `payment_date <= due_date`: paid on time.
2. `payment_date <= cutoff` and `payment_date > due_date`: paid late.
3. No payment observed by cutoff and `due_date < cutoff`: open overdue.
4. No payment observed by cutoff and `due_date >= cutoff`: open, not yet overdue.

A same-day due date is not past due. Days are calendar days using SQLite `julianday`, not business days. Early/on-time settlements have zero late days; unpaid invoices have `NULL` settled-late days and a separate past-due age.

## Metrics and denominators

| Metric | Calculation | Interpretation |
|---|---|---|
| Billed value | Sum of all included invoice face values | Invoiced volume, not accounting revenue |
| Received value | Sum of invoices fully settled by cutoff | Cash collected under the single-payment assumption |
| Open AR | Sum of invoices unsettled at cutoff | Includes future-due balances |
| Overdue AR | Sum of open invoices with due date before cutoff | Current overdue exposure, not expected loss |
| Paid-late value | Sum of already-settled invoices paid after due date | Historical delayed volume, not still-uncollected cash |
| Late-payment rate | Late settled count / all settled count × 100 | Excludes open invoices; subject to settlement selection and right censoring |
| Average settled delay | Mean late days among paid-late invoices only | Excludes early/on-time and open invoices |
| Overdue share of open AR | Overdue AR / open AR × 100 | Value-weighted portfolio composition |
| Weighted overdue age | Σ(overdue cents × past-due days) / Σ(overdue cents) | Age of currently overdue value; excludes not-due AR |
| Top-five concentration | Overdue value of first five customers / all overdue value × 100 | Scope of a first collection batch; not an expected recovery rate |

Undefined denominators yield `NULL`, never a fabricated zero. Monetary aggregation remains in cents; float arithmetic is used for ratios and final chart/display conversion only.

## Monthly reconciliation

Billing is grouped by issue month. Receipts are independently grouped by payment month. A recursive calendar keeps intervening months even if one side has no activity. With zero opening AR and no credits/write-offs:

`closing AR = cumulative billed − cumulative receipts`

This monthly bridge answers when invoices were issued and settled. It does not estimate seasonality from a single synthetic year or include expenses, tax, investment or financing cash flows.

## Prioritization

Customers are ranked by overdue value descending, then oldest overdue invoice descending, then ID ascending. `LEFT JOIN` retains customers with no eligible invoices. A cumulative window measures how much overdue value is covered by moving down the queue. There is no statistical default model, fitted risk score or assumed collection uplift.

## Validation and boundaries

CSV import checks exact headers, valid ISO calendar dates, primary keys, foreign keys, positive integer cents and chronological consistency. The test fixtures independently calculate representative totals and cover payment/due-date boundaries, aging cutoffs, a leap year, future records, no-denominator scenarios and reproducibility. The committed manifest fingerprints CSV and SQL sources.

Limitations: no partial payments, installment schedules, credits, refunds, write-offs, disputes, opening balances, FX or time zones. Due dates are assumed contractually correct, and payment dates assume settlement rather than initiation. “Unpaid” does not prove a default. A real implementation would use payment transactions and invoice allocations, reconcile to the AR subledger, and review disputes before escalation.

Earlier cutoff runs are valid reconstructions only under these simplified assumptions. Later cutoffs are rejected because the source ends on December 31, 2025. Comparing successive snapshots would require new source records rather than advancing the clock over stale data.
