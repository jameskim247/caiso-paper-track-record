"""Aggregate 2022 risk report: transaction fees only, no individual orders."""
import csv,hashlib,io,json,tempfile
from decimal import Decimal,ROUND_HALF_EVEN
from pathlib import Path
import risk_legacy_verify

CASE_SHA='81a187140961df630f268c7dbcd1dfdb6015e1f366dd58c7f6e231d44eea5eb2'
RATE=Decimal('0.1265');SEGMENT_FEE=Decimal('0.005')
DAILY=['event','date','method','per_leg_mw','status','submitted_leg_mwh','cleared_leg_mwh','gross_pnl','transaction_fees','pnl','pnl_extra_025','pnl_extra_050','pnl_extra_100','cumulative_pnl','pnl_drawdown']
SUMMARY=['event','start_date','end_date','calendar_days','method','per_leg_mw','pnl_basis','submitted_leg_mwh','cleared_leg_mwh','gross_pnl','transaction_fees','pnl','pnl_extra_025','pnl_extra_050','pnl_extra_100','max_pnl_drawdown','worst_day_pnl','bounded_days']

def need(x,msg):
 if not x:raise ValueError(msg)
def digest(b):return hashlib.sha256(b).hexdigest()
def num(x):
 x=Decimal(str(x));need(x.is_finite(),'Nonfinite risk value');return x
def rounded(x):return format(x.quantize(Decimal('.0001'),rounding=ROUND_HALF_EVEN),'f')
def dump_csv(rows,columns):
 s=io.StringIO(newline='');w=csv.DictWriter(s,fieldnames=columns,lineterminator='\n');w.writeheader();w.writerows(rows);return s.getvalue().encode()
def dump(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def stress_markdown(days,summary,audit):
    """Render the disclosed aggregate diagnostic from the verified tables."""
    def money(value):
        value=num(value)
        return ('-' if value<0 else '')+'$'+format(abs(value),',.0f')
    def qty(value):return format(num(value),',.1f')
    by_day={r['date']:r for r in days}
    submitted=sum(int(x['segments']) for x in audit['days'])
    covered=sum(int(x['selected_order_cells_with_four_intervals']) for x in audit['days'])
    need(submitted>0 and covered<=submitted,'Invalid risk price coverage')
    percentage=Decimal(100)*Decimal(covered)/Decimal(submitted)
    return f'''# Historical heat-wave replay

Retrospective development diagnostic; not executed trades, independent strategy validation or a tail-loss limit.

| Event / book | P&L after transaction fees | Event drawdown | Cleared leg-MWh | Price coverage |
| --- | ---: | ---: | ---: | ---: |
| September 2022 / parent fallback, 10 MW | {money(summary['pnl'])} | {money(abs(num(summary['max_pnl_drawdown'])))} | {qty(summary['cleared_leg_mwh'])} | {percentage:.1f}% |

## What drove the result

September 1 lost {money(by_day['2022-09-01']['pnl'])} and September 6 lost {money(by_day['2022-09-06']['pnl'])}. The cumulative drawdown reached {money(abs(num(by_day['2022-09-06']['pnl_drawdown'])))} on September 6. Gains of {money(by_day['2022-09-07']['pnl'])} and {money(by_day['2022-09-08']['pnl'])} on September 7–8 reduced the event loss. One September 8 bid tied the clearing price; the figures assume no quantity cleared at equality.

Price coverage is the share of reconstructed submitted node-hours with complete day-ahead prices and four distinct finite real-time intervals. It does not establish actual awards or historical tradability. The replay uses a parent fallback because frozen network and weather inputs were unavailable; historical input publication times and decision timestamps are not proven. Price impact and capacity are unverified.

P&L includes modeled CAISO transaction fees only. Uplift, forecasted movement, other settlement adjustments and execution costs are unavailable or excluded, so it is not complete net P&L. [Fee assumptions](../docs/fees.md).

[Event totals](stress.csv) · [Daily detail](stress_daily.csv). The source bindings and preserved aggregate audit evidence do not disclose orders or node identities.
'''

def validate(e):
 need(set(e)=={'schema','legacy_files','independent_audit','fee_inputs'} and e['schema']=='risk-fee-evidence-v1','Invalid risk evidence')
 legacy=e['legacy_files'];names={'stress.csv','stress_daily.csv','source_anchor.json','publication.json'}
 need(set(legacy)==names and all(isinstance(x,str) for x in legacy.values()),'Invalid legacy inventory')
 with tempfile.TemporaryDirectory(prefix='risk-legacy-verification-') as tmp:
  root=Path(tmp);folder=root/'data/risk';folder.mkdir(parents=True)
  for name,body in legacy.items():(folder/name).write_bytes(body.encode())
  risk_legacy_verify.verify_risk(root)
 anchor=json.loads(legacy['source_anchor.json']);audit_raw=e['independent_audit'].encode();audit=json.loads(audit_raw);fee_raw=e['fee_inputs'].encode();fee=json.loads(fee_raw)
 need(digest(audit_raw)==anchor['source_bindings']['independent_receipt_sha256'],'Independent historical receipt changed')
 need(digest(fee_raw)==CASE_SHA and fee['source_audit_sha256']==digest(audit_raw),'Fee input receipt changed')
 need(fee['schema']=='risk-fee-only-inputs-v1' and fee['method']=='no-award-at-equality','Risk scenario mislabelled')
 need(len(fee['rows'])==len(audit['days'])==9,'Risk day count')
 for r,a in zip(fee['rows'],audit['days']):
  need(r['date']==a['date'] and num(r['segments'])==num(a['segments']) and num(r['submitted_leg_mwh'])==num(a['submitted_leg_mwh']) and num(r['cleared_leg_mwh'])==num(a['cleared_leg_mwh_low']) and num(r['unknown_award_count'])==num(a['unknown_leg_hours']),'Risk source amounts changed')
  need(num(a['gross_low'])-Decimal('.0000001')<=num(r['gross'])<=num(a['gross_high'])+Decimal('.0000001'),'Risk gross outside verified bounds')
 return anchor,fee

def build(e):
 old,fee=validate(e);days=[];cum=Decimal(0);peak=Decimal(0);mdd=Decimal(0);totals={k:Decimal(0) for k in ['submitted','cleared','gross','fees','pnl','extra_025','extra_050','extra_100']};profits=[]
 for r in fee['rows']:
  gross=num(r['gross']);q=num(r['cleared_leg_mwh']);submitted=num(r['submitted_leg_mwh']);fee_charge=q*RATE+num(r['segments'])*SEGMENT_FEE;pnl=gross-fee_charge;cum+=pnl;peak=max(peak,cum);mdd=max(mdd,peak-cum);profits.append(pnl)
  vals={'submitted':submitted,'cleared':q,'gross':gross,'fees':fee_charge,'pnl':pnl,'extra_025':pnl-q*Decimal('.25'),'extra_050':pnl-q*Decimal('.50'),'extra_100':pnl-q}
  for k,v in vals.items():totals[k]+=v
  days.append({'event':'september-2022-heat-wave','date':r['date'],'method':'retrospective_parent_fallback','per_leg_mw':10,'status':'priced_bounded' if r['unknown_award_count'] else 'settled',
   'submitted_leg_mwh':rounded(submitted),'cleared_leg_mwh':rounded(q),'gross_pnl':rounded(gross),'transaction_fees':rounded(fee_charge),'pnl':rounded(pnl),'pnl_extra_025':rounded(vals['extra_025']),'pnl_extra_050':rounded(vals['extra_050']),'pnl_extra_100':rounded(vals['extra_100']),'cumulative_pnl':rounded(cum),'pnl_drawdown':rounded(cum-peak)})
 s={'event':'september-2022-heat-wave','start_date':days[0]['date'],'end_date':days[-1]['date'],'calendar_days':len(days),'method':'retrospective_parent_fallback','per_leg_mw':10,'pnl_basis':'after_transaction_fees','submitted_leg_mwh':rounded(totals['submitted']),'cleared_leg_mwh':rounded(totals['cleared']),'gross_pnl':rounded(totals['gross']),'transaction_fees':rounded(totals['fees']),'pnl':rounded(totals['pnl']),'pnl_extra_025':rounded(totals['extra_025']),'pnl_extra_050':rounded(totals['extra_050']),'pnl_extra_100':rounded(totals['extra_100']),'max_pnl_drawdown':rounded(-mdd),'worst_day_pnl':rounded(min(profits)),'bounded_days':sum(r['unknown_award_count']>0 for r in fee['rows'])}
 tables={'stress_daily.csv':dump_csv(days,DAILY),'stress.csv':dump_csv([s],SUMMARY)}
 anchor={'schema':'risk-fee-only-v1','event':s['event'],'method':s['method'],'quantity_mw_per_leg':10,'pnl_basis':'after_transaction_fees','market_services_rate':'0.1265','segment_fee':'0.005','settlement_adjustments':'unavailable','tie_awards':'assume_none_cleared','historical_data_vintage_proven':False,'causal_event_decision_timestamp_proven':False,'network_and_weather_features':'unavailable; frozen parent fallback','price_impact_and_capacity':'unverified','legacy_anchor_sha256':digest(e['legacy_files']['source_anchor.json'].encode()),'independent_receipt_sha256':old['source_bindings']['independent_receipt_sha256'],'fee_inputs_sha256':CASE_SHA,'files_sha256':{n:digest(b) for n,b in tables.items()}}
 tables['source_anchor.json']=dump(anchor);tables['publication.json']=dump({'schema':'risk-fee-publication-v1','state':'verified_retrospective_parent_fallback_diagnostic','anchor_sha256':digest(tables['source_anchor.json'])})
 tables['stress.md']=stress_markdown(days,s,json.loads(e['independent_audit'])).encode()
 return tables

