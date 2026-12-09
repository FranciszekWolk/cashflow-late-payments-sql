-- One row. Paid-late amount is historical settled volume, NOT outstanding cash.
SELECT MAX(as_of_date) AS as_of_date,
       COUNT(*) AS invoice_count,
       COUNT(DISTINCT customer_id) AS active_customers,
       COALESCE(SUM(invoice_amount_cents), 0) AS billed_amount_cents,
       COALESCE(SUM(CASE WHEN paid_as_of IS NOT NULL THEN invoice_amount_cents ELSE 0 END), 0)
           AS received_amount_cents,
       COALESCE(SUM(open_amount_cents), 0) AS open_amount_cents,
       COALESCE(SUM(overdue_amount_cents), 0) AS overdue_amount_cents,
       COALESCE(SUM(CASE WHEN payment_status = 'late' THEN invoice_amount_cents ELSE 0 END), 0)
           AS paid_late_amount_cents,
       SUM(CASE WHEN payment_status = 'late' THEN 1 ELSE 0 END) AS paid_late_count,
       SUM(CASE WHEN paid_as_of IS NOT NULL THEN 1 ELSE 0 END) AS paid_count,
       SUM(CASE WHEN snapshot_status = 'open_overdue' THEN 1 ELSE 0 END) AS overdue_count,
       AVG(CASE WHEN payment_status = 'late' THEN days_late_paid END) AS avg_days_late_paid,
       100.0 * SUM(CASE WHEN payment_status = 'late' THEN 1 ELSE 0 END)
           / NULLIF(SUM(CASE WHEN paid_as_of IS NOT NULL THEN 1 ELSE 0 END), 0)
           AS late_rate_paid_pct,
       100.0 * SUM(overdue_amount_cents) / NULLIF(SUM(open_amount_cents), 0)
           AS overdue_share_open_pct,
       1.0 * SUM(overdue_amount_cents * days_past_due)
           / NULLIF(SUM(overdue_amount_cents), 0) AS weighted_days_past_due
FROM invoice_metrics;
