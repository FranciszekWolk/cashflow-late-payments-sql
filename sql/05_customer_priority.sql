-- Preaggregate invoices BEFORE joining customers to preserve grain.
-- This is a transparent collection queue, not a probability-of-default score.
WITH balances AS (
    SELECT customer_id, COUNT(*) AS invoice_count,
           SUM(open_amount_cents) AS open_amount_cents,
           SUM(overdue_amount_cents) AS overdue_amount_cents,
           SUM(CASE WHEN days_past_due > 30 THEN overdue_amount_cents ELSE 0 END)
               AS overdue_31_plus_cents,
           MAX(days_past_due) AS oldest_days_past_due,
           SUM(CASE WHEN payment_status = 'late' THEN invoice_amount_cents ELSE 0 END)
               AS paid_late_amount_cents,
           SUM(CASE WHEN payment_status = 'late' THEN 1 ELSE 0 END) AS paid_late_count,
           SUM(CASE WHEN paid_as_of IS NOT NULL THEN 1 ELSE 0 END) AS paid_count,
           AVG(CASE WHEN payment_status = 'late' THEN days_late_paid END) AS avg_days_late_paid,
           1.0 * SUM(overdue_amount_cents * days_past_due)
               / NULLIF(SUM(overdue_amount_cents), 0) AS weighted_days_past_due
    FROM invoice_metrics
    GROUP BY customer_id
), customer_metrics AS (
    SELECT c.customer_id, c.customer_name, c.segment, c.payment_terms_days,
           COALESCE(b.invoice_count, 0) AS invoice_count,
           COALESCE(b.open_amount_cents, 0) AS open_amount_cents,
           COALESCE(b.overdue_amount_cents, 0) AS overdue_amount_cents,
           COALESCE(b.overdue_31_plus_cents, 0) AS overdue_31_plus_cents,
           COALESCE(b.oldest_days_past_due, 0) AS oldest_days_past_due,
           COALESCE(b.paid_late_amount_cents, 0) AS paid_late_amount_cents,
           COALESCE(b.paid_late_count, 0) AS paid_late_count,
           COALESCE(b.paid_count, 0) AS paid_count,
           b.avg_days_late_paid, b.weighted_days_past_due,
           100.0 * b.paid_late_count / NULLIF(b.paid_count, 0) AS late_rate_paid_pct
    FROM customers AS c
    LEFT JOIN balances AS b ON c.customer_id = b.customer_id
)
SELECT ROW_NUMBER() OVER (
           ORDER BY overdue_amount_cents DESC, oldest_days_past_due DESC, customer_id
       ) AS collection_priority,
       *,
       100.0 * SUM(overdue_amount_cents) OVER (
           ORDER BY overdue_amount_cents DESC, oldest_days_past_due DESC, customer_id
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) / NULLIF(SUM(overdue_amount_cents) OVER (), 0) AS cumulative_overdue_share_pct
FROM customer_metrics
ORDER BY collection_priority;
