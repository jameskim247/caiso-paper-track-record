"""Public qualifications for an unattended historical recovery."""

from datetime import date, datetime, time, timedelta
import re
from zoneinfo import ZoneInfo

FIRST = '2026-12-07'
SCHEMA = 'missed-cutoff-replay-v1'
LA = ZoneInfo('America/Los_Angeles')


def day_from_path(name):
    match = re.fullmatch(r'historical/(\d{4}-\d{2}-\d{2})\.json', name)
    if not match or match[1] < FIRST:
        return None
    try:
        return date.fromisoformat(match[1]).isoformat()
    except ValueError:
        return None


def qualifies(proof, day, current):
    if day_from_path('historical/' + day + '.json') != day:
        return False
    op = date.fromisoformat(day)
    signal = op - timedelta(days=1)
    cutoff = datetime.combine(signal, time(9, 55), LA)
    start = datetime.combine(op, time(), LA)
    end = datetime.combine(op + timedelta(days=1), time(), LA)
    try:
        dates = [datetime.fromisoformat(proof[k]) for k in (
            'prepared_utc', 'latest_input_received_utc', 'registry_created_utc',
            'deadline_utc', 'reconciled_utc')]
        if any(d.utcoffset() is None for d in dates):
            return False
        prepared, latest, registry, deadline, reconciled = dates
        return (
            proof['recovery_schema'] == SCHEMA and proof['operating_day'] == day
            and proof['bid_day'] == signal.isoformat() and proof['operating_month'] == day[:7]
            and proof['verified'] is True and proof['missed_cutoff'] is True
            and proof['precutoff_proof'] is False and proof['historical_prebid_input_proven'] is False
            and proof['funded_trades'] is False and proof['evidence'] == 'historical_reconstruction'
            and proof['per_leg_mw'] == 10 and proof['independent_source_captures'] == 2
            and proof['four_distinct_fmm_intervals'] is True and len(proof['raw_zip_hashes']) == 4
            and all(re.fullmatch('[0-9a-f]{64}', h) for h in proof['raw_zip_hashes'])
            and all(re.fullmatch('[0-9a-f]{64}', proof[k]) for k in (
                'prepared_manifest_sha256', 'model_registry_sha256', 'private_audit_sha256',
                'private_input_sha256', 'independent_receipt_sha256'))
            and prepared.astimezone(LA).date() == signal
            and latest <= prepared < start and registry < start
            and date.fromisoformat(proof['last_training_label']) <= op.replace(day=1) - timedelta(days=2)
            and cutoff == deadline and end <= reconciled <= current
        )
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
