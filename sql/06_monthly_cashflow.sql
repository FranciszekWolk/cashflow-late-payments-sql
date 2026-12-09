-- Calendar cash movement: bills by issue month, receipts by PAYMENT month.
-- Do not put eventual receipts into the month the invoice was issued.
WITH RECURSIVE calendar(month) AS (
    SELECT strftime('%Y-%m-01', MIN(invoice_date)) FROM invoice_metrics
    UNION ALL
    SELECT date(month, '+1 month') FROM calendar
    WHERE month < (SELECT strftime('%Y-%m-01', as_of_date) FROM analysis_parameters)
), billed AS (
    SELECT strftime('%Y-%m-01', invoice_date) AS month,
           SUM(invoice_amount_cents) AS billed_amount_cents
    FROM invoice_metrics GROUP BY 1
), received AS (
    SELECT strftime('%Y-%m-01', paid_as_of) AS month,
           SUM(invoice_amount_cents) AS received_amount_cents
    FROM invoice_metrics WHERE paid_as_of IS NOT NULL GROUP BY 1
), combined AS (
    SELECT c.month, COALESCE(b.billed_amount_cents, 0) AS billed_amount_cents,
           COALESCE(r.received_amount_cents, 0) AS received_amount_cents
    FROM calendar AS c
    LEFT JOIN billed AS b ON c.month = b.month
    LEFT JOIN received AS r ON c.month = r.month
    WHERE c.month IS NOT NULL
)
SELECT *, billed_amount_cents - received_amount_cents AS net_ar_change_cents,
       SUM(billed_amount_cents - received_amount_cents) OVER (
           ORDER BY month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS cumulative_ar_cents
FROM combined
ORDER BY month;
