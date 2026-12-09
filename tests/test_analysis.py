"""Small hand-calculated fixtures verify semantics, not just SQL syntax."""
from __future__ import annotations

import csv
import sqlite3
import tempfile
import unittest
from pathlib import Path

from scripts.generate_data import generate
from scripts.run_analysis import ROOT, build_database, export_results, query_results, strict_date


def fixture() -> sqlite3.Connection:
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.executescript((ROOT / 'sql/00_schema.sql').read_text(encoding='utf-8'))
    conn.execute("INSERT INTO analysis_parameters VALUES (1, '2025-03-31')")
    conn.executemany('INSERT INTO customers VALUES (?, ?, ?, ?)',
                     [('C1', 'Alpha', 'Retail', 30), ('C2', 'Beta', 'Services', 30),
                      ('C3', 'No invoices', 'Retail', 30)])
    conn.executemany('INSERT INTO invoices VALUES (?, ?, ?, ?, ?, ?)', [
        ('I1', 'C1', '2025-01-01', '2025-01-31', '2025-01-31', 10000),
        ('I2', 'C2', '2025-01-01', '2025-01-31', '2025-02-10', 20000),
        ('I3', 'C1', '2025-02-01', '2025-02-28', None, 30000),
        ('I4', 'C1', '2025-03-01', '2025-03-31', None, 40000),
        ('I5', 'C2', '2025-03-01', '2025-04-15', None, 50000),
        ('I6', 'C2', '2025-03-01', '2025-03-15', '2025-04-02', 60000),
        ('I7', 'C1', '2025-04-01', '2025-04-30', None, 70000),
        ('I8', 'C2', '2025-01-01', '2025-01-02', '2025-01-01', 80000),
    ])
    conn.executescript((ROOT / 'sql/01_invoice_metrics.sql').read_text(encoding='utf-8'))
    return conn


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.conn = fixture()
        self.metrics = {r['invoice_id']: dict(r) for r in self.conn.execute('SELECT * FROM invoice_metrics')}
        self.results = query_results(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_due_date_payment_is_on_time(self):
        self.assertEqual(self.metrics['I1']['payment_status'], 'on_time')
        self.assertEqual(self.metrics['I1']['days_late_paid'], 0)

    def test_late_payment_uses_calendar_days(self):
        self.assertEqual(self.metrics['I2']['days_late_paid'], 10)
        self.assertEqual(self.metrics['I2']['open_amount_cents'], 0)

    def test_unpaid_on_due_date_is_not_overdue(self):
        self.assertEqual(self.metrics['I4']['snapshot_status'], 'open_not_due')
        self.assertIsNone(self.metrics['I4']['days_late_paid'])

    def test_unpaid_future_due_date_is_not_overdue(self):
        self.assertEqual(self.metrics['I5']['overdue_amount_cents'], 0)

    def test_future_payment_does_not_leak_into_snapshot(self):
        self.assertEqual(self.metrics['I6']['snapshot_status'], 'open_overdue')
        self.assertEqual(self.metrics['I6']['days_past_due'], 16)
        self.assertIsNone(self.metrics['I6']['paid_as_of'])

    def test_future_invoice_is_excluded(self):
        self.assertNotIn('I7', self.metrics)

    def test_early_payment_has_zero_late_days(self):
        self.assertEqual(self.metrics['I8']['days_late_paid'], 0)

    def test_exact_reconciliation(self):
        s = self.results['portfolio_summary'][0]
        self.assertEqual((s['billed_amount_cents'], s['received_amount_cents'], s['open_amount_cents']),
                         (290000, 110000, 180000))
        self.assertEqual(s['overdue_amount_cents'], 90000)
        self.assertEqual(s['paid_late_amount_cents'], 20000)

    def test_rate_denominator_contains_only_settled_invoices(self):
        self.assertAlmostEqual(self.results['portfolio_summary'][0]['late_rate_paid_pct'], 100 / 3)

    def test_weighted_age_has_correct_amount_denominator(self):
        self.assertEqual(self.results['portfolio_summary'][0]['weighted_days_past_due'], 21)

    def test_queue_is_based_on_current_overdue_balance(self):
        rows = self.results['customer_priority']
        self.assertEqual([r['customer_id'] for r in rows], ['C2', 'C1', 'C3'])
        self.assertAlmostEqual(rows[0]['cumulative_overdue_share_pct'], 200 / 3)
        self.assertEqual(rows[-1]['cumulative_overdue_share_pct'], 100)
        self.assertEqual(rows[-1]['invoice_count'], 0)
        self.assertIsNone(rows[-1]['late_rate_paid_pct'])

    def test_receipts_use_payment_month_and_keep_zero_months(self):
        rows = self.results['monthly_cashflow']
        self.assertEqual([r['received_amount_cents'] for r in rows], [90000, 20000, 0])
        self.assertEqual(rows[-1]['cumulative_ar_cents'], 180000)

    def test_aging_totals_reconcile(self):
        rows = self.results['receivables_aging']
        self.assertEqual(sum(r['open_amount_cents'] for r in rows), 180000)
        self.assertEqual(sum(r['overdue_amount_cents'] for r in rows), 90000)
        self.assertEqual(self.metrics['I3']['aging_bucket'], '02_31_to_60')

    def test_aging_boundaries(self):
        for days, expected in [(1, '01_1_to_30'), (30, '01_1_to_30'), (31, '02_31_to_60'),
                               (60, '02_31_to_60'), (61, '03_61_to_90'), (90, '03_61_to_90'), (91, '04_91_plus')]:
            self.conn.execute("UPDATE analysis_parameters SET as_of_date = date('2025-02-28', ?)",
                              (f'+{days} days',))
            row = self.conn.execute("SELECT aging_bucket FROM invoice_metrics WHERE invoice_id = 'I3'").fetchone()
            self.assertEqual(row[0], expected)

    def test_leap_year_date_arithmetic(self):
        self.conn.execute("INSERT INTO invoices VALUES ('leap', 'C1', '2024-02-01', '2024-02-28', '2024-03-01', 100)")
        days = self.conn.execute("SELECT days_late_paid FROM invoice_metrics WHERE invoice_id = 'leap'").fetchone()[0]
        self.assertEqual(days, 2)

    def test_no_settled_or_overdue_balances_returns_null_rates(self):
        self.conn.execute('DELETE FROM invoices')
        self.conn.execute("INSERT INTO invoices VALUES ('only', 'C1', '2025-03-01', '2025-04-01', NULL, 100)")
        s = query_results(self.conn)['portfolio_summary'][0]
        self.assertIsNone(s['late_rate_paid_pct'])
        self.assertIsNone(s['weighted_days_past_due'])

    def test_integrity_rejects_bad_invoice_records(self):
        records = [
            ('I1', 'C1', '2025-01-01', '2025-02-01', None, 100),
            ('badfk', 'MISSING', '2025-01-01', '2025-02-01', None, 100),
            ('negative', 'C1', '2025-01-01', '2025-02-01', None, -100),
            ('fraction', 'C1', '2025-01-01', '2025-02-01', None, 100.5),
            ('baddue', 'C1', '2025-02-01', '2025-01-01', None, 100),
            ('badpay', 'C1', '2025-02-01', '2025-03-01', '2025-01-01', 100),
        ]
        for row in records:
            with self.subTest(invoice=row[0]), self.assertRaises(sqlite3.IntegrityError):
                self.conn.execute('INSERT INTO invoices VALUES (?, ?, ?, ?, ?, ?)', row)

    def test_strict_dates(self):
        for value in ('2025-02-30', '2025-1-1', '20250101', ''):
            with self.subTest(value=value), self.assertRaises(ValueError):
                strict_date(value)

    def test_empty_snapshot_exports_without_division_by_zero(self):
        self.conn.execute("UPDATE analysis_parameters SET as_of_date = '2020-01-01'")
        with tempfile.TemporaryDirectory() as tmp:
            # Use a valid data folder for the provenance manifest only.
            folder = Path(tmp)
            (folder / 'customers.csv').write_text('fixture', encoding='utf-8')
            (folder / 'invoices.csv').write_text('fixture', encoding='utf-8')
            results = export_results(self.conn, folder, folder / 'results', '2020-01-01')
            self.assertEqual(results['portfolio_summary'][0]['invoice_count'], 0)
            self.assertEqual(results['monthly_cashflow'], [])


class ReproducibilityTests(unittest.TestCase):
    def test_generator_and_checked_in_data_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            generate(data_dir)
            for name in ('customers.csv', 'invoices.csv'):
                self.assertEqual((data_dir / name).read_bytes(), (ROOT / 'data' / name).read_bytes())
            conn = build_database(data_dir)
            try:
                results = query_results(conn)
                summary = results['portfolio_summary'][0]
                self.assertEqual(summary['invoice_count'], 1800)
                self.assertEqual(summary['billed_amount_cents'],
                                 summary['received_amount_cents'] + summary['open_amount_cents'])
                self.assertEqual(sum(r['amount_cents'] for r in results['payment_status']),
                                 summary['billed_amount_cents'])
                self.assertEqual(sum(r['open_amount_cents'] for r in results['receivables_aging']),
                                 summary['open_amount_cents'])
                self.assertEqual(sum(r['overdue_amount_cents'] for r in results['customer_priority']),
                                 summary['overdue_amount_cents'])
                self.assertEqual(results['monthly_cashflow'][-1]['cumulative_ar_cents'],
                                 summary['open_amount_cents'])
                self.assertEqual(conn.execute('PRAGMA foreign_key_check').fetchall(), [])
                for name, actual in results.items():
                    with (ROOT / 'results' / f'{name}.csv').open(newline='', encoding='utf-8') as stream:
                        saved = list(csv.DictReader(stream))
                    text_rows = [{k: '' if v is None else str(v) for k, v in row.items()} for row in actual]
                    self.assertEqual(saved, text_rows, name)
            finally:
                conn.close()

    def test_import_rejects_invalid_source_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            generate(data_dir)
            path = data_dir / 'invoices.csv'
            text = path.read_text(encoding='utf-8')
            with path.open(newline='', encoding='utf-8') as stream:
                first_date = next(csv.DictReader(stream))['invoice_date']
            path.write_text(text.replace(first_date, '2025-02-30', 1), encoding='utf-8')
            with self.assertRaises(ValueError):
                build_database(data_dir)

    def test_import_rejects_missing_required_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            generate(data_dir)
            path = data_dir / 'invoices.csv'
            with path.open(newline='', encoding='utf-8') as stream:
                reader = csv.DictReader(stream)
                fields, rows = reader.fieldnames, list(reader)
            rows[0]['invoice_date'] = ''
            with path.open('w', newline='', encoding='utf-8') as stream:
                writer = csv.DictWriter(stream, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaises(ValueError):
                build_database(data_dir)


if __name__ == '__main__':
    unittest.main()
