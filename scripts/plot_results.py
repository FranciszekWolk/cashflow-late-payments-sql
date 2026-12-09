"""Render portfolio figures from exported SQL results (optional matplotlib)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parents[1]
NAVY, TEAL, ORANGE = '#15324f', '#147d92', '#c05a24'


def load(name: str) -> list[dict]:
    with (ROOT / 'results' / f'{name}.csv').open(newline='', encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


def finish(fig, ax, name: str, as_of: str, source: str) -> None:
    ax.spines[['top', 'right']].set_visible(False)
    ax.set_axisbelow(True)
    fig.text(0.02, 0.02, f'SYNTHETIC DATA | As of {as_of} | Source: results/{source}.csv',
             fontsize=9, color='#4c5967')
    fig.tight_layout(rect=(0, 0.055, 1, 1))
    fig.savefig(ROOT / 'assets' / name, dpi=170, facecolor='white')
    plt.close(fig)


def main() -> None:
    (ROOT / 'assets').mkdir(exist_ok=True)
    as_of = json.loads((ROOT / 'results/run_manifest.json').read_text(encoding='utf-8'))['as_of_date']
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11,
                         'axes.titleweight': 'bold', 'axes.labelcolor': NAVY,
                         'text.color': NAVY, 'axes.titlesize': 16})

    data = load('receivables_aging')
    labels = {'not_due': 'Not yet overdue', '01_1_to_30': '1–30 days', '02_31_to_60': '31–60 days',
              '03_61_to_90': '61–90 days', '04_91_plus': '91+ days'}
    values = [int(r['open_amount_cents']) / 100 for r in data]
    fig, ax = plt.subplots(figsize=(10.5, 5.3))
    bars = ax.bar([labels[r['aging_bucket']] for r in data], values,
                  color=[TEAL if r['aging_bucket'] == 'not_due' else ORANGE for r in data], width=.63)
    ax.bar_label(bars, labels=[f'${v:,.0f}' for v in values], padding=5, fontsize=10)
    ax.set(title='How much outstanding value is past due?', ylabel='Outstanding invoice value (USD)')
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f'${value / 1000:,.0f}k'))
    ax.set_ylim(0, max(values, default=1) * 1.22 or 1)
    ax.grid(axis='y', alpha=.17)
    finish(fig, ax, 'receivables_aging.png', as_of, 'receivables_aging')

    data = [r for r in load('customer_priority') if int(r['overdue_amount_cents']) > 0][:10][::-1]
    values = [int(r['overdue_amount_cents']) / 100 for r in data]
    fig, ax = plt.subplots(figsize=(10.5, 6.2))
    bars = ax.barh([r['customer_name'] for r in data], values, color=TEAL)
    ax.bar_label(bars, labels=[f'${v:,.0f}' for v in values], padding=5, fontsize=10)
    ax.set(title='Who should the collection team review first?', xlabel='Overdue invoice value (USD)')
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f'${value / 1000:,.0f}k'))
    ax.set_xlim(0, max(values, default=1) * 1.24 or 1)
    ax.grid(axis='x', alpha=.17)
    finish(fig, ax, 'top_overdue_customers.png', as_of, 'customer_priority')

    data = load('monthly_cashflow')
    x = list(range(len(data)))
    billed = [int(r['billed_amount_cents']) / 100 for r in data]
    received = [int(r['received_amount_cents']) / 100 for r in data]
    fig, ax = plt.subplots(figsize=(10.5, 5.3))
    ax.bar([i - .19 for i in x], billed, width=.38, color=NAVY, label='Billed by issue month')
    ax.bar([i + .19 for i in x], received, width=.38, color=TEAL, label='Collected by payment month')
    ax.set_xticks(x, [r['month'][5:7] for r in data])
    ax.set(title='Billing and collection happen in different months', xlabel='Month of 2025', ylabel='Invoice value (USD)')
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f'${value / 1000000:.1f}m'))
    ax.set_ylim(0, max(billed + received, default=1) * 1.25 or 1)
    ax.grid(axis='y', alpha=.17)
    ax.legend(frameon=False, loc='upper left', ncol=2, fontsize=10)
    finish(fig, ax, 'monthly_billing_collections.png', as_of, 'monthly_cashflow')
    print('Rendered three figures from results/*.csv.')


if __name__ == '__main__':
    main()
