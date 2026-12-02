"""Verify aggregate-only September 2022 risk tables and provenance bindings."""
import csv
import hashlib
import json
from decimal import Decimal,ROUND_CEILING,ROUND_FLOOR
from pathlib import Path


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def need(value,message):
    if not value:raise ValueError(message)
def mdd(values):
    equity=peak=worst=Decimal(0)
    for x in values:
        equity+=x;peak=max(peak,equity);worst=max(worst,peak-equity)
    return worst


def verify_risk(root):
    p=Path(root)/'data/risk'
    names=('stress.csv','stress_daily.csv','source_anchor.json','publication.json')
    need(all((p/n).is_file() for n in names),'Incomplete event risk publication')
    a=json.loads((p/'source_anchor.json').read_text());publication=json.loads((p/'publication.json').read_text())
    need(a['schema']=='caiso-heatwave-2022-anchor-v1','Risk anchor schema')
    need(publication['state']=='verified_retrospective_parent_fallback_diagnostic','Risk status')
    need(publication['anchor_sha256']==sha(p/'source_anchor.json'),'Risk anchor drift')
    need(a['event']=='september-2022-heat-wave' and a['quantity_mw_per_leg']==10,'Wrong event or size')
    need(a['method']=='retrospective_parent_fallback' and not a['historical_data_vintage_proven'] and
         not a['causal_event_decision_timestamp_proven'],'Missing limitations')
    for n in ('stress.csv','stress_daily.csv'):need(a['files_sha256'][n]==sha(p/n),'Risk table drift')
    for v in a['source_bindings'].values():
        need(len(v)==64 and all(c in '0123456789abcdef' for c in v),'Malformed source binding')
    with (p/'stress_daily.csv').open(newline='') as f:rows=list(csv.DictReader(f))
    with (p/'stress.csv').open(newline='') as f:summary=list(csv.DictReader(f))
    need(len(summary)==1 and [r['date'] for r in rows]==[f'2022-09-{i:02d}' for i in range(1,10)],'Event day coverage')
    summary=summary[0]
    need(summary['start_date']=='2022-09-01' and summary['end_date']=='2022-09-09' and summary['calendar_days']=='9','Event window')
    need(summary['event']=='september-2022-heat-wave' and summary['method']=='retrospective_parent_fallback' and summary['per_leg_mw']=='10','Event summary identity')
    fields=('gross_low','gross_high','base_net_low','base_net_high','stress_net_low','stress_net_high',
            'submitted_leg_mwh','cleared_leg_mwh_low','cleared_leg_mwh_high',
            'supply_mwh_low','supply_mwh_high','demand_mwh_low','demand_mwh_high',
            'unmatched_mwh_low','unmatched_mwh_high')
    for r in rows:
        need(r['event']=='september-2022-heat-wave' and r['source_complete']=='true' and r['method']=='retrospective_parent_fallback' and r['per_leg_mw']=='10','Invalid daily record')
        for key in ('gross','base_net','stress_net','cleared_leg_mwh','supply_mwh','demand_mwh','unmatched_mwh','base_worst_hour','stress_worst_hour'):
            need(Decimal(r[key+'_low'])<=Decimal(r[key+'_high']),'Invalid bounds')
        need(Decimal(0)<=Decimal(r['cleared_leg_mwh_low'])<=Decimal(r['cleared_leg_mwh_high'])<=Decimal(r['submitted_leg_mwh']),'Invalid volume')
        for side in ('low','high'):
            need(Decimal(r[f'supply_mwh_{side}'])+Decimal(r[f'demand_mwh_{side}'])==Decimal(r[f'cleared_leg_mwh_{side}']),
                 'Cleared supply and demand mismatch')
        need(Decimal(0)<=Decimal(r['unmatched_mwh_low'])<=Decimal(r['unmatched_mwh_high'])<=Decimal(r['cleared_leg_mwh_high']),
             'Invalid unmatched volume')
        for label in ('base','stress'):
            for side in ('low','high'):
                need(1<=int(r[f'{label}_worst_hour_he_{side}'])<=24,'Invalid worst hour')
    for key in fields:need(sum((Decimal(r[key]) for r in rows),Decimal(0))==Decimal(summary[key]),'Event total mismatch')
    need(sum(int(r['unknown_leg_hours']) for r in rows)==int(summary['unknown_leg_hours']),'Tie count mismatch')
    for label in ('base','stress'):
        lo=[Decimal(r[label+'_net_low']) for r in rows];hi=[Decimal(r[label+'_net_high']) for r in rows]
        need(mdd(hi)==Decimal(summary[label+'_mdd_low']) and mdd(lo)==Decimal(summary[label+'_mdd_high']),'Drawdown mismatch')
        need(min(lo)==Decimal(summary[label+'_worst_day_low']) and min(hi)==Decimal(summary[label+'_worst_day_high']),'Worst-day mismatch')
        for side in ('low','high'):
            key=f'{label}_worst_hour_{side}';pick=min(rows,key=lambda r:Decimal(r[key]))
            need(Decimal(pick[key])==Decimal(summary[key]) and pick['date']==summary[f'{label}_worst_hour_date_{side}']
                 and pick[f'{label}_worst_hour_he_{side}']==summary[f'{label}_worst_hour_he_{side}'],'Worst-hour mismatch')
        qlo=Decimal(summary['cleared_leg_mwh_low']);qhi=Decimal(summary['cleared_leg_mwh_high'])
        need(qlo>0 and qhi>=qlo,'Invalid event volume')
        corners=[Decimal(summary[f'{label}_net_{side}'])/q for side in ('low','high') for q in (qlo,qhi)]
        need(min(corners).quantize(Decimal('.000001'),rounding=ROUND_FLOOR)==Decimal(summary[label+'_edge_low']) and
             max(corners).quantize(Decimal('.000001'),rounding=ROUND_CEILING)==Decimal(summary[label+'_edge_high']),'Event edge mismatch')
    return {'state':publication['state'],'days':len(rows),'anchor_sha256':publication['anchor_sha256']}


if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser();a.add_argument('--root',default=str(Path(__file__).resolve().parents[1]))
    print(json.dumps(verify_risk(a.parse_args().root),sort_keys=True))
