PRAGMA foreign_keys = ON;

CREATE TABLE customers (
    customer_id TEXT PRIMARY KEY,
    customer_name TEXT NOT NULL,
    segment TEXT NOT NULL,
    payment_terms_days INTEGER NOT NULL CHECK (payment_terms_days IN (14, 30, 45, 60))
);

-- Store money in integer cents: no floating-point rounding in financial totals.
CREATE TABLE invoices (
    invoice_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(customer_id),
    invoice_date TEXT NOT NULL,
    due_date TEXT NOT NULL CHECK (due_date >= invoice_date),
    payment_date TEXT CHECK (payment_date IS NULL OR payment_date >= invoice_date),
    invoice_amount_cents INTEGER NOT NULL
        CHECK (typeof(invoice_amount_cents) = 'integer' AND invoice_amount_cents > 0)
);

CREATE INDEX idx_invoices_customer ON invoices(customer_id);
CREATE INDEX idx_invoices_due_date ON invoices(due_date);

-- Exactly one snapshot date per run, supplied by the runner, never DATE('now').
CREATE TABLE analysis_parameters (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    as_of_date TEXT NOT NULL
);
