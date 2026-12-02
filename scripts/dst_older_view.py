"""Render the dated, independently reconciled older clock-change record."""
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re

EVIDENCE='proof/dst-replay-2024-to-2026.json'
NOTE='data/docs/dst-replay-2024-to-2026.md'
EXPECTED='2f8f2eaf916e6e54f92a4311373dfa4f13a69b1e4bb97a609a2ea04ae4f53f38'
SOURCE=Path('/var/lib/caiso-network-publication/dst-older-calendar-v1/independent-aggregate.json')
DATES=('2024-03-10','2024-03-11','2024-11-03','2024-11-04','2025-03-09','2025-03-10',
       '2025-11-02','2025-11-03','2026-03-08','2026-03-09')
HOURS=((24,23),(23,24),(24,25),(25,24),(24,23),(23,24),(24,25),(25,24),(24,23),(23,24))
FIELDS={'date','signal_date','signal_day_hours','operating_day_hours','gross_pnl','transaction_fees',
        'pnl_after_transaction_fees','cleared_leg_mwh','submitted_leg_mwh','submitted_segments','tied_leg_hours',
        'weather_enabled','network_enabled','hypothetical','historical_reconstruction','pre_cutoff_proof',
        'distinct_fmm_intervals_per_selected_hour','two_source_captures_per_market','decisions_match_reference',
        'replay_sha256','calendar_adapter_sha256','selected_price_receipts'}


def require(value,message):
    if not value:raise ValueError(message)


def checked(body):
    from cost_view import rate
    from datetime import date, timedelta
    require(hashlib.sha256(body).hexdigest()==EXPECTED,'Older DST replay audit hash differs')
    evidence=json.loads(body)
    days=evidence['days']
    require(set(evidence)=={'schema','days'} and evidence['schema']=='core-dst-older-historical-replay-v1' and
            tuple(row['date'] for row in days)==DATES,'Unexpected older DST replay dates')
    for row, hours in zip(days,HOURS,strict=True):
        require(set(row)==FIELDS and (row['signal_day_hours'],row['operating_day_hours'])==hours and
                row['signal_date']==str(date.fromisoformat(row['date'])-timedelta(days=1)) and
                all(re.fullmatch('[a-f0-9]{64}',row[k]) for k in ('replay_sha256','calendar_adapter_sha256')) and
                row['hypothetical'] is True and row['historical_reconstruction'] is True and
                row['pre_cutoff_proof'] is False and row['decisions_match_reference'] is True and
                row['two_source_captures_per_market'] is True and row['distinct_fmm_intervals_per_selected_hour']==4,
                'Older DST replay has incomplete verification')
        captures=row['selected_price_receipts']
        require({item['market'] for item in captures}=={'dam','fmm'} and len(captures)==2,
                'Older DST replay sources differ')
        for item in captures:
            require(set(item)=={'market','first_zip','second_zip','first_receipt','second_receipt'} and
                    item['first_receipt']!=item['second_receipt'] and
                    all(re.fullmatch('[a-f0-9]{64}',item[key]) for key in
                        ('first_zip','second_zip','first_receipt','second_receipt')),'Missing independent capture hashes')
        submitted,cleared,gross,fees,pnl=[Decimal(str(row[key])) for key in
            ('submitted_leg_mwh','cleared_leg_mwh','gross_pnl','transaction_fees','pnl_after_transaction_fees')]
        require(cleared%10==0 and type(row['submitted_segments']) is int and type(row['tied_leg_hours']) is int and
                row['tied_leg_hours']>=0 and 0<=cleared<=submitted==10*row['submitted_segments'] and submitted>0 and
                cleared+10*row['tied_leg_hours']<=submitted and fees==cleared*rate(row['date'])+Decimal('.005')*row['submitted_segments'] and
                pnl==gross-fees,'Older DST replay arithmetic mismatch')
    return {row['date']:row for row in days}


def render(body):
    lines=['# Historical DST replays for 2024–2026','',
           'These are hypothetical 10 MW historical replays. The original signed historical ledger preserves its zero-volume entries. The main tables use the independently reconciled replay amounts and the applicable transaction fees. Historical availability at the bid cutoff is unproven. Tied bids are assumed to receive zero quantity.','',
           '| Operating day | Submitted leg-MWh | Cleared leg-MWh | P&L after transaction fees |',
           '| --- | ---: | ---: | ---: |']
    for row in checked(body).values():
        lines.append(f"| {row['date']} | {row['submitted_leg_mwh']:,.0f} | {row['cleared_leg_mwh']:,.0f} | ${row['pnl_after_transaction_fees']:,.2f} |")
    lines+=['','[Independent replay receipt](../../proof/dst-replay-2024-to-2026.json)','']
    return '\n'.join(lines).encode()


def inject(repo):
    require(not SOURCE.is_symlink() and SOURCE.stat().st_uid==0 and not (SOURCE.stat().st_mode&0o077),
            'Older DST source receipt must be root-owned and private')
    body=SOURCE.read_bytes()
    checked(body)
    (repo/EVIDENCE).write_bytes(body)
    (repo/'scripts/dst_older_view.py').write_bytes(Path(__file__).read_bytes())


def verify(repo):
    checked((repo/EVIDENCE).read_bytes())
