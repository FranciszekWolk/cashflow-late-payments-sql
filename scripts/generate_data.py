"""Create entirely fictional invoices. No company or third-party records used."""
from __future__ import annotations

import calendar
import csv
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = 20251231
AS_OF = date(2025, 12, 31)


def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def generate(output: Path) -> None:
    rng = random.Random(SEED)
    customers, profiles = [], {}
    for number in range(1, 61):
        customer_id = f'C{number:03d}'
        terms = rng.choice([14, 30, 30, 45, 60])
        customers.append(dict(customer_id=customer_id, customer_name=f'Customer {number:03d}',
                              segment=rng.choice(['Retail', 'Wholesale', 'Services']),
                              payment_terms_days=terms))
        # Hidden simulation profiles create variation, not predictive labels.
        profiles[customer_id] = (terms, rng.uniform(0.10, 0.65), rng.uniform(0.02, 0.20))

    invoices = []
    for month in range(1, 13):
        for _ in range(150):
            customer_id = rng.choice(customers)['customer_id']
            terms, late_probability, unresolved_probability = profiles[customer_id]
            issued = date(2025, month, rng.randint(1, calendar.monthrange(2025, month)[1]))
            due = issued + timedelta(days=terms)
            draw = rng.random()
            if draw < unresolved_probability:
                paid = None
            elif draw < unresolved_probability + late_probability:
                paid = due + timedelta(days=rng.choice([1, 3, 7, 14, 21, 30, 45, 60, 90]))
            else:
                paid = due - timedelta(days=rng.randint(0, min(terms, 10)))
            # CSV is a snapshot: future eventual payments are not disclosed.
            if paid is not None and paid > AS_OF:
                paid = None
            invoices.append(dict(invoice_id=f'INV-{len(invoices) + 1:05d}', customer_id=customer_id,
                                 invoice_date=issued.isoformat(), due_date=due.isoformat(),
                                 payment_date=paid.isoformat() if paid else '',
                                 invoice_amount_cents=rng.randint(25000, 2500000)))
    write_csv(output / 'customers.csv', list(customers[0]), customers)
    write_csv(output / 'invoices.csv', list(invoices[0]), invoices)


if __name__ == '__main__':
    generate(ROOT / 'data')
    print('Generated 60 fictional customers and 1,800 invoices (seed 20251231).')
