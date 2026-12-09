SELECT snapshot_status, COUNT(*) AS invoice_count,
       SUM(invoice_amount_cents) AS amount_cents,
       100.0 * COUNT(*) / SUM(COUNT(*)) OVER () AS invoice_share_pct
FROM invoice_metrics
GROUP BY snapshot_status
ORDER BY snapshot_status;
