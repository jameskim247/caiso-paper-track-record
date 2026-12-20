"""Verify one aggregate record, its derived tables and its file manifest. Standard library only."""
import csv,datetime as dt,hashlib,json,math,re,statistics,sys
from decimal import Decimal as D,ROUND_HALF_UP
from pathlib import Path
from itertools import groupby
from zoneinfo import ZoneInfo
from xml.etree import ElementTree

root=Path(__file__).resolve().parents[1]
manifest='proof/records.sha256'
def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(data):return hashlib.sha256(data).hexdigest()
def rows(name):
    with (root/f'data/core/{name}.csv').open(encoding='utf8',newline='') as f:
        data=csv.DictReader(f,strict=True)
        require(data.fieldnames and len(set(data.fieldnames))==len(data.fieldnames),'schema '+name)
        out=list(data)
        require(out and all(None not in r and None not in r.values() for r in out),'fields '+name)
        if 'id' in out[0]:
            require(len({r['id'] for r in out if re.fullmatch('[0-9a-f]{16}',r['id'])})==len(out),'duplicate identifier')
        return out
def content():
    entries=[]
    for top in root.iterdir():
        if top.name=='.git':continue
        for p in ([top] if top.is_file() else top.rglob('*')):
            require(not p.is_symlink(),'symlink')
            if not p.is_file() or '__pycache__' in p.parts:continue
            name=p.relative_to(root).as_posix()
            if name!=manifest:entries.append((name,sha(p.read_bytes())))
    return ''.join(f'{digest}  {name}\n' for name,digest in sorted(entries)).encode()
def drawdown(xs):
    total=high=low=D(0)
    for x in xs:
        total+=x
        high=max(high,total)
        low=min(low,total-high)
    return low
def ratio(xs):
    sd=statistics.stdev(xs) if len(xs)>1 else None
    return round(float(statistics.mean(xs)/sd)*math.sqrt(365),6) if sd else None
def compare_ratio(s,v):require((float(s) if s else None)==v,'Sharpe')
def num(s):
    n=D(s)
    require(n.is_finite(),'nonfinite')
    return n
def groups(daily,name):
    def key(r):
        d=dt.date.fromisoformat(r['date'])
        return d.isocalendar()[:2] if name=='weekly' else (d.year,d.month) if name=='monthly' else d.year
    for _,g in groupby(daily,key):yield list(g)
def window(a,g):
    require((a.get('period_start',a.get('start_date')),a.get('period_end',a.get('end_date')),int(a['calendar_days']))==(g[0]['date'],g[-1]['date'],len(g)),'period coverage')
    return [num(r['pnl']) for r in g if r['pnl']],sum(r['status']=='estimated' for r in g)
def rollups(daily,spp):
    for name in ['weekly','monthly','summary']:
        for a,g in zip(rows(name),groups(daily,name),strict=True):
            require('status' not in a and 'classification' not in a,'aggregate schema')
            v,n=window(a,g)
            if spp:
                settlement_period(a,g,v,n)
                continue
            require(int(a['reported_days'])==len(v),'priced dates')
            if v:
                require((num(a['pnl']),num(a['worst_day']),num(a['max_drawdown']))==(sum(v),min(v),drawdown(v)),'aggregate '+name)
            else:require(len({r['status'] for r in g})==1 and not any(a[k] for k in ('pnl','worst_day','max_drawdown')),'empty period')
def accounts(detail,annual):
    for a,g in zip(annual,groups(detail,'summary'),strict=True):
        v,n=window(a,g)
        y=int(a['year'])
        require(a['year']==g[0]['date'][:4] and a['currency']=='USD' and (int(a['days']),int(a['estimated_days']))==(len(v),n),'annual coverage')
        if not v:
            require(not any(a[k] for k in ('pnl','roc','sharpe','max_drawdown','required_capital','as_of')),'unpriced account')
            continue
        priced=[r for r in g if r['pnl']]
        require(a['as_of']==priced[-1]['date'],'annual basis')
        require(num(a['pnl'])==sum(v) and num(a['max_drawdown'])==drawdown(v),'annual results')
        compare_ratio(a['sharpe'],ratio(v))
        if not a['required_capital']:
            require(not a['roc'],'orphan return')
            continue
        capital,roc=num(a['required_capital']),num(a['roc'])
        require(capital>0 and capital+D('.005')>=2*abs(drawdown(v)),'loss reserve')
        interest=capital*roc-sum(v)
        eps=D('.01')*(1+abs(roc))+capital*D('1e-10')
        bound=D('.04')*(capital+sum(max(0,x) for x in v))*len(v)/(dt.date(y+1,1,1)-dt.date(y,1,1)).days
        require(-eps<=interest<=bound+eps,'interest bound')
def documents(annual):
    docs=root/'data/docs'
    pdf,=docs.glob('*.pdf')
    overview,=docs.glob('*overview.md')
    require(pdf.read_bytes().startswith(b'%PDF-'),'PDF')
    ElementTree.parse(docs/'assets/performance.svg')
    for p in (root/'README.md',overview):
        text=p.read_text(encoding='utf8')
        require('Required capital' in text and 'ROC' in text and ('4%' in text or not any(r['required_capital'] for r in annual)),'funding disclosure')
        for a in annual:
            if not a['days'] or not int(a['days']):continue
            line,=[s for s in text.splitlines() if s.startswith('| '+a['year']+' ')]
            if not a['required_capital']:
                require(format(num(a['pnl']),',.2f') in line and line.endswith('| — | — |'),'missing funding cells')
                continue
            for token in (f"{num(a['pnl']):,.2f}",f"{num(a['required_capital']):,.2f}",f"{num(a['roc']):.2%}"):
                require(token in line,'document value '+a['year'])
        for name in re.findall(r'\]\(([^)]+)\)',text):
            dest=(p.parent/name).resolve()
            require(dest.is_relative_to(root) and dest.is_file(),'broken link')
def reconcile():
    require((root/manifest).read_bytes()==content(),'manifest mismatch')
    require({p.stem for p in root.rglob('*.csv') if '.git' not in p.parts}=={'daily','weekly','monthly','summary','performance','capital'},'table set')
    daily,detail,annual=map(rows,['daily','performance','capital'])
    require(len({(a['product'],a['edition']) for a in annual})==1 and re.fullmatch('[0-9a-f]{16}',annual[0]['edition']),'mixed edition')
    product=annual[0]['product']
    spp=product=='SPP'
    start=dt.date(2022 if spp else 2023,1,1)
    end=max(a['date'] for a in daily if a['pnl'])
    total=high=D(0)
    history=[]
    for i,(a,b) in enumerate(zip(daily,detail,strict=True)):
        ds=a['date']
        require(ds==str(start+dt.timedelta(days=i)) and all(a[k]==b[k] for k in ('date','pnl','cumulative_pnl','status')),'daily coverage')
        require(a['pnl_drawdown' if spp else 'drawdown']==b['drawdown'],'daily drawdown')
        if not a['pnl']:
            require(not any(b[k] for k in ('cumulative_pnl','drawdown','rolling_sharpe_30')) and ((ds>end and a['status'] in ('pending','awaiting_final','awaiting_rates')) or (product=='CAISO' and ds[:4]=='2023' and a['status']=='')),'gap '+ds)
            continue
        require(a['status'] in ('estimated','settled' if spp else 'reported') or (product=='CAISO' and ds>='2026-12-17' and a['status']=='retrospective_simulation' and num(a['pnl']).is_finite()),'daily status')
        if spp and ds=='2026-12-06':total=high=D(0)
        x=num(a['pnl'])
        if product=='CAISO' and ds=='2026-07-29':require(x==0,'suspended auction')
        total+=x
        high=max(total,high)
        require(num(a['cumulative_pnl'])==total and num(b['drawdown'])==total-high,'running result')
        history.append(float(x))
        compare_ratio(b['rolling_sharpe_30'],ratio(history[-30:]) if len(history)>=30 else None)
    if spp:receipts(daily)
    rollups(daily,spp)
    accounts(detail,annual)
    documents(annual)
    return annual
def validate():
    annual=reconcile()
    require(set(annual[0])==set('year product period_start period_end as_of currency pnl sharpe max_drawdown days calendar_days required_capital roc estimated_days edition'.split()),'capital schema')
    require(set(rows('performance')[0])==set('date status pnl cumulative_pnl drawdown rolling_sharpe_30'.split()),'performance schema')
    for p in [root/'README.md',*list((root/'data/docs').rglob('*.md')),*list((root/'data/docs').rglob('*.svg'))]:
        require(not re.search('private review|unverified|funding inputs require verification',p.read_text(encoding='utf8'),re.I),'private document')
    if '--require-current' in sys.argv:
        require(dt.date.fromisoformat(annual[-1]['as_of'])>=dt.datetime.now(ZoneInfo('America/Los_Angeles')).date()-dt.timedelta(days=3),'stale record')
    print('Verified aggregate record')

if __name__=='__main__':validate()
