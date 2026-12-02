"""Aggregate-only reporting for exact and bounded CORE paper results."""
from collections import defaultdict
import csv
import datetime as dt
import io
import math
import statistics
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN

import fill_ranges
import records

METHOD = 'strict-clear-zero-at-equality-v1'
BOUND_FIELDS = {
    'cleared_mwh_lower': 'cleared_leg_mwh_lower',
    'cleared_mwh_upper': 'cleared_leg_mwh_upper',
    'base_net_pnl_lower': 'base_net_lower',
    'base_net_pnl_upper': 'base_net_upper',
    'net_pnl_lower': 'net_lower',
    'net_pnl_upper': 'net_upper',
}
SCENARIO_FIELDS = ('gross', 'base_net', 'stress_net', 'cleared_mwh')
NEW_FIELDS = [
    'cleared_mwh_lower', 'cleared_mwh_upper', 'fill_rate_lower', 'fill_rate_upper',
    'base_net_pnl_lower', 'base_net_pnl_upper', 'net_pnl_lower', 'net_pnl_upper',
    'strict_cleared_mwh', 'strict_fill_rate', 'strict_gross_pnl',
    'strict_base_net_pnl', 'strict_net_pnl',
]
COVERAGE_FIELDS = ['covered_days', 'bounded_days', 'missing_days', 'uncovered_submitted_mwh']
CUMULATIVE_FIELDS = ['cumulative_net_lower', 'cumulative_net_upper',
                     'strict_cumulative_net_pnl', 'strict_pnl_drawdown']
DAILY = records.DAILY[:-1] + NEW_FIELDS + ['per_leg_mw','sizing_basis'] + CUMULATIVE_FIELDS + ['proof_id']
PERIOD = records.PERIOD[:-1] + COVERAGE_FIELDS + NEW_FIELDS + ['proof_id']
SUMMARY = records.SUMMARY[:-1] + ['bounded_days', 'missing_days', 'proof_id']
INTEGER_FIELDS = records.INTEGERS | set(COVERAGE_FIELDS[:3]) | {'per_leg_mw'}

# The compact presentation is derived from the complete, proof-bound ledger.
# It never treats a price tie as a known award: its status and README disclose
# the no-award-at-equality reporting convention.
def compact_fields(fields):
    removed = {'pending_awarded_mw', 'decision_proof_id', 'source_proof_id'}
    return [k for k in fields if k not in removed and
            not any(word in k for word in ('lower', 'upper', 'strict'))]

COMPACT_DAILY = compact_fields(DAILY)
COMPACT_PERIOD = compact_fields(PERIOD)
COMPACT_SUMMARY = compact_fields(SUMMARY)

def compact_table(name, values):
    fields = (COMPACT_DAILY if name == 'daily.csv' else COMPACT_SUMMARY
              if name == 'summary.csv' else COMPACT_PERIOD)
    out = []
    for original in values:
        row = {k: original[k] for k in fields if k != 'proof_id'}
        if name == 'daily.csv':
            # Existing boundaries and missing-data propagation come from the
            # independently checked cumulative scenario, recomputed on every run.
            row['cumulative_pnl'] = original['strict_cumulative_net_pnl']
            row['pnl_drawdown'] = original['strict_pnl_drawdown']
            if original['status'] == 'priced_bounded':
                row.update(pnl=round(original['strict_net_pnl'], 4),
                           gross_pnl=round(original['strict_gross_pnl'], 4),
                           awarded_mw=original['strict_cleared_mwh'],
                           fill_rate=original['strict_fill_rate'])
        out.append(records.proved(row))
    payload = records.csv_bytes(out, fields)
    return payload + (b'\n' if name == 'daily.csv' else b'')


def read_rows(body, fields):
    reader = csv.DictReader(io.StringIO(body.decode()))
    records.check(reader.fieldnames == fields, 'Unexpected priced record columns')
    out = []
    for raw in reader:
        records.check(set(raw) == set(fields) and all(isinstance(v, str) for v in raw.values()),
                      'Malformed priced record')
        proof = raw.pop('proof_id')
        values = {
            k: v if not v or k in records.STRINGS or k in ('sizing_basis','pnl_basis','settlement_status') or k.endswith('_id')
            else int(v) if k in INTEGER_FIELDS else float(v)
            for k, v in raw.items()
        }
        records.check(all(not isinstance(v, float) or math.isfinite(v) for v in values.values()),
                      'Nonfinite priced record')
        row = records.proved(values)
        records.check(row['proof_id'] == proof, 'Priced record proof mismatch')
        out.append(row)
    return out


def within(value, low, high):
    value, low, high = map(float, (value, low, high))
    return all(map(math.isfinite, (value, low, high))) and low - 1e-7 <= value <= high + 1e-7


def daily_record(original, bound, scenario, first_new_bid):
    row = {k: original[k] for k in records.DAILY if k != 'proof_id'}
    row.update(dict.fromkeys(NEW_FIELDS, ''))
    row.update({key: original.get(key, '') for key in CUMULATIVE_FIELDS})
    cutover = (dt.date.fromisoformat(first_new_bid) + dt.timedelta(days=1)).isoformat()
    is_prior = row['date'] < cutover and bound['evidence'] == 'prospective_paper'
    row.update(per_leg_mw=5 if is_prior else 10,
               sizing_basis='sealed_prior' if is_prior else 'historical_scaled' if row['date'] < cutover else 'historical_reconstruction' if bound['evidence']=='historical_reconstruction' else 'prospective')
    if bound['net_lower'] == '':
        records.check(scenario is None and row['status'] not in ('settled', 'priced_bounded', 'execution_pending'),
                      'Strict scenario or priced status without reconciled bounds')
        records.check(all(row[k] == '' for k in
                      ('pnl', 'gross_pnl', 'awarded_mw', 'fill_rate', 'pending_awarded_mw')),
                      'Unpriced day contains an award or cash point')
        return records.proved(row)
    placed = float(bound['submitted_leg_mwh'])
    records.check(row['placed_mw'] == placed, 'Submitted volume differs from bounds')
    volume = fill_ranges.calc([bound])
    unknown = int(bound['unknown_award_leg_hours'])
    if unknown:
        records.check(row['status'] in ('execution_pending', 'priced_bounded') and
                      all(row[k] == '' for k in ('pnl', 'gross_pnl', 'awarded_mw', 'fill_rate')),
                      'Tied result has an identified point')
        records.check(isinstance(scenario, dict) and set(scenario) == set(SCENARIO_FIELDS),
                      'Missing or invalid strict scenario')
        row['status'] = 'priced_bounded'
        row['pending_awarded_mw'] = volume['cleared_mwh_upper'] - volume['cleared_mwh_lower']
    else:
        records.check(scenario is None and row['status'] == 'settled', 'Unneeded scenario on identified result')
        scenario = {
            'cleared_mwh': bound['cleared_leg_mwh_lower'],
            'gross': bound['gross_lower'],
            'base_net': bound['base_net_lower'],
            'stress_net': bound['net_lower'],
        }
    for key, stem in (('gross', 'gross'), ('base_net', 'base_net'), ('stress_net', 'net')):
        records.check(within(scenario[key], bound[stem + '_lower'], bound[stem + '_upper']),
                      'Strict scenario outside reconciled cash bounds')
    qty = float(scenario['cleared_mwh'])
    base, stress = float(scenario['base_net']), float(scenario['stress_net'])
    records.check(qty == volume['cleared_mwh_lower'] and
                  abs(base - stress - (.60 - .2216) * qty) < 1e-7,
                  'Strict scenario volume or cost difference disagrees')
    row.update({k: float(bound[v]) for k, v in BOUND_FIELDS.items()})
    row.update(fill_rate_lower=volume['fill_rate_lower'], fill_rate_upper=volume['fill_rate_upper'],
               strict_cleared_mwh=qty, strict_fill_rate=volume['fill_rate_lower'],
               strict_gross_pnl=float(scenario['gross']), strict_base_net_pnl=base, strict_net_pnl=stress)
    return records.proved(row)


def cumulative_records(daily, bounds, first):
    """Add bounded and zero-at-equality scenario equity within each cohort.

    Missing results stop the calculation until the next cohort boundary.  A
    scenario value is not an identified settlement where an award is unknown.
    """
    records.check(len(daily) == len(bounds), 'Daily cumulative input mismatch')
    unit = Decimal('0.0001')
    low = high = strict = peak = Decimal(0)
    known, previous, result = True, None, []
    for original, bound in zip(daily, bounds, strict=True):
        day = original['date']
        records.check(day == bound['date'] and (previous is None or
                      dt.date.fromisoformat(day) == dt.date.fromisoformat(previous) + dt.timedelta(days=1)),
                      'Daily cumulative date mismatch')
        if previous is None or previous < first <= day:
            low = high = strict = peak = Decimal(0)
            known = True
        row = {key: value for key, value in original.items() if key != 'proof_id'}
        row.update(dict.fromkeys(CUMULATIVE_FIELDS, ''))
        if bound['net_lower'] == '' or bound['net_upper'] == '' or row['strict_net_pnl'] == '':
            known = False
        if known:
            lo = Decimal(str(bound['net_lower']))
            hi = Decimal(str(bound['net_upper']))
            scenario = Decimal(str(row['strict_net_pnl']))
            tolerance = Decimal('0.0000001')
            records.check(lo - tolerance <= scenario <= hi + tolerance, 'Cumulative scenario outside daily bounds')
            low += lo; high += hi; strict += scenario; peak = max(peak, strict)
            row.update(cumulative_net_lower=float(low.quantize(unit,rounding=ROUND_FLOOR)),
                       cumulative_net_upper=float(high.quantize(unit,rounding=ROUND_CEILING)),
                       strict_cumulative_net_pnl=float(strict.quantize(unit,rounding=ROUND_HALF_EVEN)),
                       strict_pnl_drawdown=float((strict-peak).quantize(unit,rounding=ROUND_HALF_EVEN)))
        result.append(records.proved(row))
        previous = day
    return result


def period_records(daily, first, grain):
    groups = defaultdict(list)
    for row in daily:
        date = dt.date.fromisoformat(row['date'])
        start = date - dt.timedelta(days=date.weekday()) if grain == 'weekly' else date.replace(day=1)
        groups[row['date'] >= first, start].append(row)
    return [period_record(part) for part in groups.values()]


def period_record(part):
    covered = [d for d in part if d['status'] in ('settled', 'priced_bounded')]
    missing = [d for d in part if d['status'] not in ('settled', 'priced_bounded')]
    bounded_days = sum(d['status'] == 'priced_bounded' for d in covered)
    status = ('pending' if not covered else 'partial' if missing
              else 'priced_bounded' if bounded_days else 'settled')
    uncovered_placed = [d['placed_mw'] for d in missing if d['placed_mw'] != '']
    row = dict(period_start=part[0]['date'], period_end=part[-1]['date'], status=status,
               calendar_days=len(part), settled_days=len(covered)-bounded_days,
               covered_days=len(covered), missing_days=len(missing), bounded_days=bounded_days,
               uncovered_submitted_mwh=math.fsum(uncovered_placed) if uncovered_placed else '')
    row.update(dict.fromkeys(NEW_FIELDS + ['placed_mw', 'awarded_mw', 'pending_awarded_mw',
               'fill_rate', 'pnl', 'mean_day_pnl', 'worst_day_pnl'], ''))
    if covered:
        sums = [k for k in NEW_FIELDS if 'fill_rate' not in k]
        row.update({k: math.fsum(d[k] for d in covered) for k in sums})
        placed = math.fsum(d['placed_mw'] for d in covered)
        qty_low, qty_high = row['cleared_mwh_lower'], row['cleared_mwh_upper']
        row.update(placed_mw=placed, pending_awarded_mw=qty_high-qty_low)
        if placed:
            row.update(fill_rate_lower=round(qty_low/placed, 8), fill_rate_upper=round(qty_high/placed, 8),
                       strict_fill_rate=round(row['strict_cleared_mwh']/placed, 8))
        pnl = [d['strict_net_pnl'] for d in covered]
        row.update(awarded_mw=row['strict_cleared_mwh'], fill_rate=row['strict_fill_rate'],
                   pnl=round(math.fsum(pnl), 4), mean_day_pnl=round(statistics.mean(pnl), 6),
                   worst_day_pnl=round(min(pnl), 4))
    return records.proved(row)


def summary_record(basis, rows):
    """Calculate annual metrics on the explicit strict-clear scenario."""
    covered = [row for row in rows if row['status'] in ('settled', 'priced_bounded')]
    records.check(bool(covered), 'Cannot summarize a year without covered days')
    projected = []
    for row in covered:
        item = dict(row)
        item.update(status='settled', pnl=round(row['strict_net_pnl'], 4),
                    gross_pnl=round(row['strict_gross_pnl'], 4),
                    awarded_mw=row['strict_cleared_mwh'],
                    fill_rate=row['strict_fill_rate'], pending_awarded_mw=0.0)
        projected.append(item)
    result = records.summary(basis, projected)
    result.pop('proof_id')
    result.update(start_date=rows[0]['date'], end_date=rows[-1]['date'], calendar_days=len(rows),
                  settled_days=sum(row['status']=='settled' for row in rows),
                  bounded_days=sum(row['status']=='priced_bounded' for row in rows),
                  missing_days=len(rows)-len(covered),
                  pending_awarded_mw=math.fsum(row['pending_awarded_mw'] for row in covered))
    return records.proved(result)
