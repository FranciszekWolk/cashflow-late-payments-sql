# Data dictionary

All records are synthetic. Currency is USD throughout; dates are ISO `YYYY-MM-DD` without time zones or time-of-day. The source snapshot ends on `2025-12-31`.

## `customers.csv` → `customers`

| Column | Storage | Meaning |
|---|---|---|
| `customer_id` | TEXT, PK | Fictional customer key, `C001`–`C060` |
| `customer_name` | TEXT | Generic fictional label, not a real company |
| `segment` | TEXT | Synthetic Retail, Wholesale or Services grouping |
| `payment_terms_days` | INTEGER | Generated standard terms, 14/30/45/60 calendar days |

## `invoices.csv` → `invoices`

| Column | Storage | Meaning |
|---|---|---|
| `invoice_id` | TEXT, PK | Unique fictional invoice key |
| `customer_id` | TEXT, FK | Links to exactly one `customers.customer_id` |
| `invoice_date` | TEXT | Issue date in 2025 |
| `due_date` | TEXT | Contractual due date; can extend into 2026 |
| `payment_date` | nullable TEXT | Date of full settlement, if received by the source snapshot; blank CSV values become SQL `NULL` |
| `invoice_amount_cents` | INTEGER > 0 | Entire invoice face value in cents; `12345` means USD 123.45 |

`invoice_amount_cents` replaces the introductory exercise's `invoice_amount` field to make exact money handling explicit.

## `invoice_metrics` view

| Field | Definition |
|---|---|
| `as_of_date` | Reproducible analysis cutoff from `analysis_parameters` |
| `paid_as_of` | Payment date only if `payment_date <= as_of_date`; otherwise `NULL` |
| `payment_status` | `unpaid` if no observed settlement; otherwise `on_time` if paid by due date, else `late` |
| `snapshot_status` | `paid_on_time`, `paid_late`, `open_overdue` or `open_not_due` |
| `days_late_paid` | For settled invoices: `max(payment date − due date, 0)`; otherwise `NULL` |
| `open_amount_cents` | Face value if unpaid at cutoff; zero otherwise |
| `days_past_due` | For open invoices: `max(cutoff − due date, 0)`; zero for settled invoices |
| `overdue_amount_cents` | Face value if open with due date strictly before cutoff; zero otherwise |
| `aging_bucket` | `paid`, `not_due`, `01_1_to_30`, `02_31_to_60`, `03_61_to_90`, `04_91_plus` |

Invoices issued after the cutoff are excluded from the view entirely. All month labels in exports denote the first day of their calendar month.

## Export conventions

- `*_cents`: exact integer monetary values in USD cents.
- `*_pct`: percentage on a 0–100 scale, not a fraction.
- Blank derived CSV values represent SQL `NULL` (for example a rate with no eligible denominator).
- `collection_priority`: deterministic ordering by current overdue amount, oldest overdue age and customer ID. Customers without overdue balances remain at the end for reconciliation.
- `cumulative_overdue_share_pct`: running share of the total overdue balance along that ordering; undefined if total overdue is zero.
- `net_ar_change_cents`: billed less collected during a calendar month; not net profit or net operating cash flow.
- `cumulative_ar_cents`: running net AR change, assuming zero opening AR and no non-cash adjustments.
