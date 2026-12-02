"""Render and verify the separately identified historical clock-change replay."""
from decimal import Decimal as D
from pathlib import Path
import hashlib
import json
import re

EVIDENCE = 'proof/dst-replay-2026-11.json'
NOTE = 'data/docs/dst-replay-2026-11.md'
VERIFIER = 'scripts/dst_replay_view.py'
EXPECTED_SHA256 = '38bd32d2e90fbaa16c6d9b2c502b544e8a53d060a89a731c77dfde5e440ffed3'


def require(value, message):
    if not value:
        raise ValueError(message)


def render(raw):
    require(hashlib.sha256(raw).hexdigest()==EXPECTED_SHA256,'Historical DST receipt differs')
    evidence=json.loads(raw)
    require(evidence['schema']=='core-dst-historical-replay-v1','Historical DST evidence schema')
    lines=[
        '# November 2026 clock-change replay', '',
        'Historical paper reconstruction at 10 MW per leg. The main CSV includes these figures as historical DST replays. The original no-bid proofs remain archived. Historical input availability at the bid cutoff is unproven. Bids equal to the day-ahead clearing price are assumed to receive no award. P&L deducts modeled CAISO transaction fees.', '',
        '| Operating day | Signal day hours | Operating day hours | Submitted leg-MWh | Cleared leg-MWh | Gross P&L | Transaction fees | P&L after fees |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |',
    ]
    days=evidence['days']
    require([(d['date'],d['signal_day_hours'],d['operating_day_hours']) for d in days]==
            [('2026-11-01',24,25),('2026-11-02',25,24)],'Historical DST dates differ')
    for d in days:
        require(d['hypothetical'] is True and d['historical_reconstruction'] is True and d['pre_cutoff_proof'] is False and
                d['distinct_fmm_intervals_per_selected_hour']==4 and d['two_source_captures_per_market'] is True and
                d['decisions_match_reference'] is True,'Historical DST evidence incomplete')
        for rec in d['selected_price_receipts']:
            require(all(re.fullmatch('[a-f0-9]{64}', value) for key,value in rec.items() if key!='market') and
                    rec['first_receipt']!=rec['second_receipt'],'Independent capture receipt differs')
        qty,submitted,gross,fees,pnl=[D(str(d[k])) for k in ['cleared_leg_mwh','submitted_leg_mwh','gross_pnl','transaction_fees','pnl_after_transaction_fees']]
        require(qty>=0 and qty<=submitted==10*d['submitted_segments'] and qty%10==0 and
                fees==D('.1216')*qty+D('.005')*d['submitted_segments'] and pnl==gross-fees,'Historical DST cash mismatch')
        lines.append(f"| {d['date']} | {d['signal_day_hours']} | {d['operating_day_hours']} | {submitted:,.0f} | {qty:,.0f} | ${gross:,.2f} | ${fees:,.2f} | ${pnl:,.2f} |")
    lines+=['','[Aggregate verification evidence](../../proof/dst-replay-2026-11.json) Â· [Fee assumptions](fees.md)','']
    return '\n'.join(lines).encode()


def inject(repo):
    source=Path('/var/lib/caiso-network-publication/dst-calendar-v1-replays/independent-aggregate.json')
    require(source.stat().st_uid==0 and source.stat().st_mode&0o077==0 and not source.is_symlink(),
            'Historical replay evidence must be root-only')
    raw=source.read_bytes()
    render(raw)
    (repo/EVIDENCE).write_bytes(raw)
    (repo/VERIFIER).write_bytes(Path(__file__).read_bytes())


def verify(repo):
    render((repo/EVIDENCE).read_bytes())


def replay_rows(repo):
    raw=(repo/EVIDENCE).read_bytes()
    render(raw)
    return {day['date']: day for day in json.loads(raw)['days']}
