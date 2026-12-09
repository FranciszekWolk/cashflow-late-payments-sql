"""Load validated CSVs, execute SQLite analysis, export traceable results."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sqlite3
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AS_OF = '2025-12-31'
QUERIES = {
    'portfolio_summary': '02_portfolio_summary.sql',
    'payment_status': '03_payment_status.sql',
    'receivables_aging': '04_receivables_aging.sql',
    'customer_priority': '05_customer_priority.sql',
    'monthly_cashflow': '06_monthly_cashflow.sql',
}


def strict_date(value: str) -> str:
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError(f'Expected ISO YYYY-MM-DD date: {value!r}')
    return value


def build_database(data_dir: Path, as_of: str = DEFAULT_AS_OF) -> sqlite3.Connection:
    strict_date(as_of)
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript((ROOT / 'sql/00_schema.sql').read_text(encoding='utf-8'))
        conn.execute('INSERT INTO analysis_parameters VALUES (1, ?)', (as_of,))
        for table in ('customers', 'invoices'):
            with (data_dir / f'{table}.csv').open(newline='', encoding='utf-8') as stream:
                reader = csv.DictReader(stream)
                expected = [r[1] for r in conn.execute(f'PRAGMA table_info({table})')]
                if reader.fieldnames != expected:
                    raise ValueError(f'{table}: expected columns {expected}')
                for row in reader:
                    if table == 'invoices':
                        strict_date(row['invoice_date'])
                        strict_date(row['due_date'])
                        if row['payment_date']:
                            strict_date(row['payment_date'])
                    integer_field = 'invoice_amount_cents' if table == 'invoices' else 'payment_terms_days'
                    row[integer_field] = int(row[integer_field])
                    if 'payment_date' in row and not row['payment_date']:
                        row['payment_date'] = None
                    conn.execute(f'INSERT INTO {table} VALUES ({",".join("?" for _ in expected)})',
                                 tuple(row[field] for field in expected))
        conn.executescript((ROOT / 'sql/01_invoice_metrics.sql').read_text(encoding='utf-8'))
        conn.commit()
        return conn
    except Exception:
        conn.close()
        raise


def query_results(conn: sqlite3.Connection) -> dict[str, list[dict]]:
    return {name: [dict(row) for row in conn.execute((ROOT / 'sql' / filename).read_text(encoding='utf-8'))]
            for name, filename in QUERIES.items()}


def money(cents: int) -> str:
    return f'${cents / 100:,.2f}'


def export_results(conn: sqlite3.Connection, data_dir: Path, output: Path, as_of: str) -> dict:
    results = query_results(conn)
    output.mkdir(parents=True, exist_ok=True)
    for name, rows in results.items():
        # Even an empty result keeps its schema in the exported CSV.
        cursor = conn.execute((ROOT / 'sql' / QUERIES[name]).read_text(encoding='utf-8'))
        with (output / f'{name}.csv').open('w', newline='', encoding='utf-8') as stream:
            writer = csv.DictWriter(stream, fieldnames=[d[0] for d in cursor.description], lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
    source_paths = [data_dir / 'customers.csv', data_dir / 'invoices.csv', *sorted((ROOT / 'sql').glob('*.sql'))]
    manifest = {
        'dataset_type': 'entirely synthetic; not real company data',
        'as_of_date': as_of, 'currency': 'USD', 'money_storage': 'integer cents',
        'source_snapshot_end': DEFAULT_AS_OF,
        'files_sha256': {f'{p.parent.name}/{p.name}': hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in source_paths},
        'loaded_rows': {table: conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
                        for table in ('customers', 'invoices')},
        'included_invoices': results['portfolio_summary'][0]['invoice_count'],
    }
    (output / 'run_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8', newline='\n')
    write_findings(results, output, as_of)
    return results


def write_findings(results: dict, output: Path, as_of: str) -> None:
    s = results['portfolio_summary'][0]
    top = [c for c in results['customer_priority'] if c['overdue_amount_cents'] > 0][:5]
    top_total = sum(c['overdue_amount_cents'] for c in top)
    share = 100 * top_total / s['overdue_amount_cents'] if s['overdue_amount_cents'] else 0
    late_rate = f"{s['late_rate_paid_pct']:.1f}%" if s['late_rate_paid_pct'] is not None else 'N/A (no settled invoices)'
    weighted_age = f"{s['weighted_days_past_due']:.1f} days" if s['weighted_days_past_due'] is not None else 'N/A (no overdue balance)'
    content = f'''# Findings — synthetic demonstration

Snapshot: **{as_of}**. Currency: **USD**. Every company and invoice is fictional.
These are simulated outputs demonstrating an analytical workflow, not evidence about real businesses.

## The collection decision

Of {s['invoice_count']:,} invoices, {money(s['open_amount_cents'])} remains open.
**{money(s['overdue_amount_cents'])} is overdue** across {s['overdue_count'] or 0} invoices.
The first {len(top)} customers in the collection queue account for **{share:.1f}%** of overdue value
({money(top_total)}). Review these balances and any disputes first; the queue orders
customers by overdue value, then oldest overdue age, then customer ID to break ties.

## Historical payment behavior

{late_rate} of settled invoices were paid late. The settled-late invoice value is
{money(s['paid_late_amount_cents'])}; it has already been collected and is **not** current exposure.
The amount-weighted age of the outstanding overdue balance is {weighted_age}.
This is neither a loss estimate nor a probability of default.

## Reconciliation

| Measure | USD |
|---|---:|
| Billed | {money(s['billed_amount_cents'])} |
| Received by snapshot | {money(s['received_amount_cents'])} |
| Open receivables | {money(s['open_amount_cents'])} |

Billed = received + open. The monthly file assigns receipts to payment month and
includes months with no receipts. It assumes zero opening receivables. This is a
receivables analysis, not a full cash flow statement: costs, tax, debt and cash balances are absent.

## Collection queue (first five customers with overdue balances)

| Priority | Customer | Overdue USD | Oldest days past due |
|---:|---|---:|---:|
'''
    for c in top:
        content += f"| {c['collection_priority']} | {c['customer_name']} | {money(c['overdue_amount_cents'])} | {c['oldest_days_past_due']} |\n"
    content += '''
## Suggested operating steps for this fictional scenario

1. Validate disputed balances and contact the first customers in the queue; record an owner and promised payment date.
2. Review the 31+ day aging buckets weekly and track recoveries against the starting overdue balance.
3. Before changing credit terms, add dispute reasons, partial payments and customer context. Historical lateness alone does not justify a credit decision.

All figures come from the adjacent CSV exports. See `../docs/methodology.md` for definitions and limitations.
'''
    (output / 'findings.md').write_text(content, encoding='utf-8', newline='\n')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--as-of', default=DEFAULT_AS_OF, help='ISO snapshot date, through 2025-12-31')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'results')
    args = parser.parse_args()
    strict_date(args.as_of)
    if args.as_of > DEFAULT_AS_OF:
        parser.error('Data ends on 2025-12-31; later snapshots would invent collection history.')
    data_dir = ROOT / 'data'
    with build_database(data_dir, args.as_of) as conn:
        results = export_results(conn, data_dir, args.output_dir, args.as_of)
        build_dir = ROOT / 'build'
        build_dir.mkdir(exist_ok=True)
        with sqlite3.connect(build_dir / 'cashflow.sqlite') as target:
            conn.backup(target)
    conn.close()
    s = results['portfolio_summary'][0]
    print(f"Snapshot {args.as_of}: {s['invoice_count']} invoices; {money(s['overdue_amount_cents'])} overdue.")
    print(f'Results: {args.output_dir}')


if __name__ == '__main__':
    main()
