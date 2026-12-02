"""CORE fill-rate ranges over explicitly covered days; no private inputs."""
import csv
import datetime as dt
import io
import math
from pathlib import Path

FIELDS = ['covered_days','missing_days','covered_submitted_mwh',
          'cleared_mwh_lower','cleared_mwh_upper','fill_rate_lower','fill_rate_upper']

def read(path):
    with Path(path).open(newline='',encoding='utf-8') as f:
        return list(csv.DictReader(f))

def calc(items):
    covered=[b for b in items if all(b[k]!='' for k in
             ('submitted_leg_mwh','cleared_leg_mwh_lower','cleared_leg_mwh_upper'))]
    placed=math.fsum(float(b['submitted_leg_mwh']) for b in covered)
    lo=math.fsum(float(b['cleared_leg_mwh_lower']) for b in covered)
    hi=math.fsum(float(b['cleared_leg_mwh_upper']) for b in covered)
    if not all(math.isfinite(v) for v in (placed,lo,hi)) or not 0 <= lo <= hi <= placed+1e-7:
        raise ValueError('Invalid fill bounds')
    return dict(covered_days=len(covered),missing_days=len(items)-len(covered),
        covered_submitted_mwh=placed if covered else '',cleared_mwh_lower=lo if covered else '',
        cleared_mwh_upper=hi if covered else '',fill_rate_lower=round(lo/placed,8) if placed else '',
        fill_rate_upper=round(hi/placed,8) if placed else '')

def encoded(rows,fields):
    stream=io.StringIO(newline='');writer=csv.DictWriter(stream,fieldnames=fields,lineterminator='\n')
    writer.writeheader();writer.writerows(rows);return stream.getvalue().encode()

def expected(folder):
    folder=Path(folder);daily=read(folder/'daily.csv');bounds=read(folder/'bounds.csv')
    if [r['date'] for r in daily]!=[r['date'] for r in bounds]:raise ValueError('Fill source dates differ')
    dates=[dt.date.fromisoformat(r['date']) for r in daily]
    if not all(b-a==dt.timedelta(days=1) for a,b in zip(dates,dates[1:])):raise ValueError('Fill source dates not contiguous')
    rows=[dict(date=d['date'],status=d['status'],**calc([b])) for d,b in zip(daily,bounds)]
    result={'fill_daily.csv':encoded(rows,['date','status']+FIELDS)}
    for grain in ('weekly','monthly'):
        rows=[]
        for r in read(folder/(grain+'.csv')):
            subset=[b for b in bounds if r['period_start']<=b['date']<=r['period_end']]
            if not subset:raise ValueError('Empty fill period')
            rows.append(dict(period_start=r['period_start'],period_end=r['period_end'],status=r['status'],**calc(subset)))
        result['fill_'+grain+'.csv']=encoded(rows,['period_start','period_end','status']+FIELDS)
    return result

def write(folder):
    for name,body in expected(folder).items():(Path(folder)/name).write_bytes(body)

def verify(folder):
    for name,body in expected(folder).items():
        if (Path(folder)/name).read_bytes()!=body:raise ValueError('Fill-range table mismatch: '+name)
