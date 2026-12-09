-- Grain: one invoice issued on or before the snapshot date.
-- A payment recorded AFTER the snapshot cannot close a historical receivable.
CREATE VIEW invoice_metrics AS
WITH snapshot AS (
    SELECT i.*, p.as_of_date,
           CASE WHEN i.payment_date <= p.as_of_date THEN i.payment_date END AS paid_as_of
    FROM invoices AS i
    CROSS JOIN analysis_parameters AS p
    WHERE i.invoice_date <= p.as_of_date
), classified AS (
    SELECT *,
           CASE WHEN paid_as_of IS NULL THEN 'unpaid'
                WHEN paid_as_of <= due_date THEN 'on_time'
                ELSE 'late' END AS payment_status,
           CASE WHEN paid_as_of IS NOT NULL AND paid_as_of <= due_date THEN 'paid_on_time'
                WHEN paid_as_of IS NOT NULL THEN 'paid_late'
                WHEN due_date < as_of_date THEN 'open_overdue'
                ELSE 'open_not_due' END AS snapshot_status,
           CASE WHEN paid_as_of IS NULL THEN NULL
                ELSE MAX(0, CAST(julianday(paid_as_of) - julianday(due_date) AS INTEGER))
                END AS days_late_paid,
           CASE WHEN paid_as_of IS NULL THEN invoice_amount_cents ELSE 0 END AS open_amount_cents,
           CASE WHEN paid_as_of IS NULL AND due_date < as_of_date
                THEN CAST(julianday(as_of_date) - julianday(due_date) AS INTEGER)
                ELSE 0 END AS days_past_due
    FROM snapshot
)
SELECT *,
       CASE WHEN snapshot_status != 'open_overdue' THEN 0
            ELSE invoice_amount_cents END AS overdue_amount_cents,
       CASE WHEN paid_as_of IS NOT NULL THEN 'paid'
            WHEN days_past_due = 0 THEN 'not_due'
            WHEN days_past_due <= 30 THEN '01_1_to_30'
            WHEN days_past_due <= 60 THEN '02_31_to_60'
            WHEN days_past_due <= 90 THEN '03_61_to_90'
            ELSE '04_91_plus' END AS aging_bucket
FROM classified;
