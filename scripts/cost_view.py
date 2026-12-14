"""Versioned fee-only report; no private orders or inferred settlements."""
from collections import defaultdict
from datetime import date,datetime,timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal,ROUND_HALF_EVEN
from pathlib import Path
import hashlib,json,math
import priced_records,records

VERSION='transaction-fees-v1'
RATES=(('2024-01-01','2024-12-31','0.1376'),('2025-01-01','2025-12-31','0.1615'),('2026-01-01','2026-09-30','0.1416'),('2026-10-01','2026-12-31','0.1216'),('2027-01-01','2027-12-31','0.1375'))
POLICY={'schema':VERSION,'meaning':'P&L after CAISO market-services and bid-segment fees only; other settlement adjustments unavailable',
        'market_services_rates':[{'start':a,'end':b,'usd_per_cleared_leg_mwh':c} for a,b,c in RATES],
        'segment_usd':'0.005','incremental_cost_per_leg_mwh':['0.25','0.50','1.00'],
        'settlement_adjustments':'unavailable','previous_model_preserved':True,
        'rate_source':'https://www.caiso.com/documents/grid-management-charge-rates-2004-2026-effective-january-1-2026.pdf',
        'october_2026_rate_source':'https://www.caiso.com/notices/adjustment-to-gmc-rates-and-weim-administrative-fees-effective-trade-date-10-1-26',
        'segment_source':'https://www.caiso.com/documents/cg-cc-4515-gmc-bid-transaction-fee.docx',
        'january_2027_rate_source':'https://www.caiso.com/documents/2027-final-revenue-requirement-project-budget-and-grid-management-charge-rates-dec-09-2026.pdf#page=48',
        'rates_after_2027':'unknown_fail_closed'}
EXTRA=['pnl_basis','transaction_fees','pnl_extra_025','pnl_extra_050','pnl_extra_100']
D=Decimal

def fee_document():
 return '''# Fees and cost assumptions

P&L is hypothetical and shown after modeled CAISO Market Services and bid-segment fees only. It is **not complete net P&L**: uplift, forecasted-movement and other settlement charges or credits are unavailable and excluded, not assumed to be zero. Hypothetical segments are not verified CAISO Clean Bids.

| Operating period | Market Services per cleared leg-MWh |
| --- | ---: |
| Aug–Dec 2022 (risk test) | $0.1265 |
| 2024 | $0.1376 |
| 2025 | $0.1615 |
| Jan–Sep 2026 | $0.1416 |
| Oct–Dec 2026 | $0.1216 |
| 2027 | $0.1375 |

The model adds $0.005 per submitted positive bid segment. The $0.25, $0.50 and $1.00 per cleared leg-MWh cases are additional execution-cost sensitivities, not quotes, and also exclude unavailable settlements. Fixed business expenses and financing are excluded. The 2027 rate applies from January 1 until a verified revision. Rates after 2027 require a verified update.

Historical 10 MW results are price-taking, post-selection scenarios; actual price impact is unknown. Tied awards assume no quantity clears at equality. The sealed November 16, 2026 decision retains 5 MW. The 2022 risk test uses a retrospective parent fallback; its historical input publication times and frozen network and weather features are not proven.

See [CAISO historical rates](https://www.caiso.com/documents/grid-management-charge-rates-2004-2026-effective-january-1-2026.pdf), [October 2026 rate adjustment](https://www.caiso.com/notices/adjustment-to-gmc-rates-and-weim-administrative-fees-effective-trade-date-10-1-26) and [2027 charges, pp. 48–49](https://www.caiso.com/documents/2027-final-revenue-requirement-project-budget-and-grid-management-charge-rates-dec-09-2026.pdf#page=48).
'''

def require(x,m):
 if not x:raise ValueError(m)
def dec(x):
 x=D(str(x));require(x.is_finite(),'nonfinite reporting input');return x

def rate(day):
 for start,end,value in RATES:
  if start<=day<=end:return D(value)
 return None

def amount(x):return float(x.quantize(D('.0001'),rounding=ROUND_HALF_EVEN))

def fields(name):
 if name=='daily.csv':
  return [name for name in priced_records.COMPACT_DAILY if name not in ('per_leg_mw','sizing_basis')]
 base=priced_records.COMPACT_SUMMARY if name=='summary.csv' else priced_records.COMPACT_PERIOD
 return base[:-1]+EXTRA+['proof_id']

def segments(root,history,alias):
 root=Path(root);amend=json.loads((root/'proof'/alias/'sizing-amendment.json').read_text());h=root/'proof'/alias/'history10-aggregate.json'
 require(hashlib.sha256(h.read_bytes()).hexdigest()==amend['history10_sha256'],'Signed historical ledger changed')
 obj=json.loads(h.read_bytes());require(len(obj['rows'])==1025,'Historical ledger inventory changed')
 result={r['op_day']:r['submitted_segments'] for r in obj['rows']}
 require(len(result)==1025,'Duplicate historical segment counts')
 for r in history:
  day=r['date']
  if day in result or r['status'] not in ('settled','priced_bounded'):continue
  path=root/'proof'/alias/'historical'/f'{day}.json'
  if not path.is_file():path=root/'proof'/alias/'settlements'/f'{day}.json'
  require(path.is_file(),'Segment evidence missing')
  obj=json.loads(path.read_text());require(obj.get('verified') is True and obj.get('operating_day')==day,'Segment evidence unverified')
  result[day]=obj['cash']['submitted_segments']
 for v in result.values():require(dec(v)>=0 and dec(v)==int(dec(v)),'Invalid segment count')
 return result

def originals_for_dst(root, alias, row):
 """Bind the substitution to the original, retained no-bid ledger entry."""
 day=row['date']
 proof=json.loads((root/'proof'/alias/'historical'/f'{day}.json').read_text())
 require(row['status']=='settled' and row['placed_mw']==row['strict_cleared_mwh']==row['strict_gross_pnl']==0 and
         row['per_leg_mw']==10 and proof['operating_day']==day and proof['precutoff_proof'] is False and
         proof['independent_receipt_sha256']==row['settlement_proof_id'], 'Original DST proof binding differs')
 return proof


def report_through(root,alias='core'):
 """Use the publication's Pacific date so the projection is reproducible."""
 publication=json.loads((root/'data'/alias/'publication.json').read_text(encoding='utf-8'))
 generated=datetime.fromisoformat(publication['generated_utc'])
 require(generated.tzinfo is not None,'Publication time must have an offset')
 return (generated.astimezone(ZoneInfo('America/Los_Angeles')).date()-timedelta(days=2)).isoformat()

def project(root,full,first,alias='core'):
 """Return public CSV bytes; source `full` is already checked by old verifier."""
 root=Path(root);pol=json.loads((root/'proof'/alias/'cost-model.json').read_text());require(pol==POLICY,'Cost policy changed')
 cutoff=report_through(root,alias)
 originals=full['daily.csv'];counts=segments(root,originals,alias);modified=[];fee_by_day={};raw_net={}
 import dst_replay_view, dst_older_view
 older=dst_older_view.checked((root/dst_older_view.EVIDENCE).read_bytes())
 replays={**dst_replay_view.replay_rows(root),**older}
 seen=set()
 for src in originals:
  if src['date']>cutoff:continue
  row=dict(src);day=src['date'];r=rate(day)
  if day in replays:
   replay=replays[day]
   if day in older:
    # The signed historical ledger was hash-checked by segments().
    require(counts[day]==0 and src['status']=='settled' and src['per_leg_mw']==10 and
            src['placed_mw']==src['strict_cleared_mwh']==src['strict_gross_pnl']==0,
            'Older DST replay does not bind to a signed historical zero')
    proof_hash=dst_older_view.EXPECTED
   else:
    original=originals_for_dst(root,alias,src)
    require(counts[day]==0 and original['no_bid'] is True and original['verified'] is True,
            'Historical DST substitution lacks a verified original no-bid proof')
    proof_hash=dst_replay_view.EXPECTED_SHA256
   require(src['signal_date']==replay['signal_date'] and r is not None,
           'Audited DST replay does not match the fee projection')
   placed=dec(replay['submitted_leg_mwh']);q=dec(replay['cleared_leg_mwh']);gross=dec(replay['gross_pnl'])
   cost=q*r+dec(replay['submitted_segments'])*D('.005');net=gross-cost
   require(cost==dec(replay['transaction_fees']) and net==dec(replay['pnl_after_transaction_fees']),
           'Reported DST fees or P&L differ from the independent audit')
   row.update(placed_mw=float(placed),strict_cleared_mwh=float(q),strict_gross_pnl=float(gross),
              strict_net_pnl=float(net),strict_fill_rate=round(float(q/placed),8),
              cleared_mwh_lower=float(q),cleared_mwh_upper=float(q)+10*replay['tied_leg_hours'],
              pending_awarded_mw=float(10*replay['tied_leg_hours']),
              status='priced_bounded' if replay['tied_leg_hours'] else 'settled',
              sizing_basis='historical_dst_replay',settlement_proof_id=proof_hash)
   fee_by_day[day]=cost;raw_net[day]=net;seen.add(day)
  elif src['status'] in ('settled','priced_bounded'):
   require(day in counts,'Missing segment count')
   if r is None:
    row['status']='fee_pending';row['strict_net_pnl']=''
   else:
    q=dec(src['strict_cleared_mwh']);gross=dec(src['strict_gross_pnl']);cost=q*r+dec(counts[day])*D('.005');net=gross-cost
    fee_by_day[day]=cost;raw_net[day]=net;row['strict_net_pnl']=float(net)
  modified.append(row)
 require(seen==set(replays),'A verified DST replay is missing from the reporting dates')
 # Carry a missing result forward as unavailable; recompute everything when recovered.
 equity=D(0);peak=D(0);known=True;prev=None;cumul={}
 for row in modified:
  day=row['date']
  if prev is None or prev<first<=day:equity=peak=D(0);known=True
  if day not in raw_net:known=False
  if known:
   equity+=raw_net[day];peak=max(peak,equity);cumul[day]=(amount(equity),amount(equity-peak))
  prev=day
 dayrows=[]
 daily_fields=[k for k in fields('daily.csv') if k!='proof_id']
 for src in modified:
  row={k:src[k] for k in daily_fields};day=src['date']
  if src['sizing_basis'] in ('historical_reconstruction','historical_dst_replay'):
   row['status']+='_historical' 
  row.update(cumulative_pnl=cumul[day][0] if day in cumul else '',pnl_drawdown=cumul[day][1] if day in cumul else '')
  if day in raw_net:
   row.update(pnl=amount(raw_net[day]),gross_pnl=amount(dec(src['strict_gross_pnl'])),awarded_mw=src['strict_cleared_mwh'],fill_rate=src['strict_fill_rate'])
  else:row['pnl']=''
  dayrows.append(records.proved(row))
 groups={}
 for grain in ('weekly','monthly'):
  buckets=defaultdict(list)
  for row in modified:
   d=date.fromisoformat(row['date']);start=d-timedelta(days=d.weekday()) if grain=='weekly' else d.replace(day=1)
   buckets[start].append(row)
  groups[grain+'.csv']=[priced_records.period_record(part) for part in buckets.values()]
 latest=max(r['date'] for r in modified if r['status'] in ('settled','priced_bounded'))
 byyear=[]
 for year in sorted({r['date'][:4] for r in modified if r['date']<=latest}):
  part=[r for r in modified if r['date'].startswith(year) and r['date']<=latest]
  if any(r['status'] in ('settled','priced_bounded') for r in part):byyear.append(priced_records.summary_record('year_'+year,part))
 groups['summary.csv']=byyear
 result={'daily.csv':records.csv_bytes(dayrows,fields('daily.csv'))+b'\n'}
 daymap={r['date']:r for r in modified}
 for name,values in groups.items():
  rows=[]
  for src in values:
   f=priced_records.COMPACT_SUMMARY if name=='summary.csv' else priced_records.COMPACT_PERIOD
   row={k:src[k] for k in f if k!='proof_id'};start=src['start_date'] if name=='summary.csv' else src['period_start'];end=src['end_date'] if name=='summary.csv' else src['period_end']
   part=[r for r in modified if start<=r['date']<=end and r['date'] in raw_net]
   total=sum((raw_net[r['date']] for r in part),D(0));q=sum((dec(r['strict_cleared_mwh']) for r in part),D(0));fees=sum((fee_by_day[r['date']] for r in part),D(0))
   row.update(pnl_basis='after_transaction_fees',transaction_fees=amount(fees) if part else '',
        **{f'pnl_extra_{tag}':amount(total-q*x) if part else '' for tag,x in [('025',D('.25')),('050',D('.50')),('100',D('1'))]})
   rows.append(records.proved(row))
  result[name]=records.csv_bytes(rows,fields(name))
 return result


