# Findings — synthetic demonstration

Snapshot: **2025-12-31**. Currency: **USD**. Every company and invoice is fictional.
These are simulated outputs demonstrating an analytical workflow, not evidence about real businesses.

## The collection decision

Of 1,800 invoices, $4,759,814.24 remains open.
**$2,929,543.31 is overdue** across 249 invoices.
The first 5 customers in the collection queue account for **20.0%** of overdue value
($586,010.03). Review these balances and any disputes first; the queue orders
customers by overdue value, then oldest overdue age, then customer ID to break ties.

## Historical payment behavior

36.7% of settled invoices were paid late. The settled-late invoice value is
$6,469,566.77; it has already been collected and is **not** current exposure.
The amount-weighted age of the outstanding overdue balance is 129.4 days.
This is neither a loss estimate nor a probability of default.

## Reconciliation

| Measure | USD |
|---|---:|
| Billed | $22,551,488.68 |
| Received by snapshot | $17,791,674.44 |
| Open receivables | $4,759,814.24 |

Billed = received + open. The monthly file assigns receipts to payment month and
includes months with no receipts. It assumes zero opening receivables. This is a
receivables analysis, not a full cash flow statement: costs, tax, debt and cash balances are absent.

## Collection queue (first five customers with overdue balances)

| Priority | Customer | Overdue USD | Oldest days past due |
|---:|---|---:|---:|
| 1 | Customer 009 | $142,582.76 | 338 |
| 2 | Customer 047 | $121,528.34 | 307 |
| 3 | Customer 037 | $111,301.16 | 233 |
| 4 | Customer 052 | $106,230.87 | 350 |
| 5 | Customer 048 | $104,366.90 | 287 |

## Suggested operating steps for this fictional scenario

1. Validate disputed balances and contact the first customers in the queue; record an owner and promised payment date.
2. Review the 31+ day aging buckets weekly and track recoveries against the starting overdue balance.
3. Before changing credit terms, add dispute reasons, partial payments and customer context. Historical lateness alone does not justify a credit decision.

All figures come from the adjacent CSV exports. See `../docs/methodology.md` for definitions and limitations.
