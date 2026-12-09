-- Outstanding balance only; not-yet-due invoices remain visible separately.
SELECT aging_bucket, COUNT(*) AS invoice_count,
       SUM(open_amount_cents) AS open_amount_cents,
       SUM(overdue_amount_cents) AS overdue_amount_cents
FROM invoice_metrics
WHERE paid_as_of IS NULL
GROUP BY aging_bucket
ORDER BY CASE WHEN aging_bucket = 'not_due' THEN 0 ELSE 1 END, aging_bucket;
