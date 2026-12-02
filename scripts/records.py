import csv,hashlib,io,json,math,statistics as st
DAILY='date,signal_date,status,pnl,gross_pnl,cumulative_pnl,pnl_drawdown,placed_mw,awarded_mw,fill_rate,pending_awarded_mw,decision_proof_id,settlement_proof_id,source_proof_id,proof_id'.split(',')
PERIOD='period_start,period_end,status,calendar_days,settled_days,placed_mw,awarded_mw,pending_awarded_mw,fill_rate,pnl,mean_day_pnl,worst_day_pnl,proof_id'.split(',')
SUMMARY='basis,start_date,end_date,calendar_days,settled_days,placed_mw,awarded_mw,pending_awarded_mw,fill_rate,total_pnl,gross_pnl,costs,mean_day_pnl,median_day_pnl,daily_pnl_stdev,annualized_pnl_mean_to_stdev,worst_day_pnl,pnl_es10,max_pnl_drawdown,annualized_zero_target_sortino,winning_day_fraction,profit_factor,best_day_fraction_of_total_pnl,top_five_days_fraction_of_total_pnl,ex_top_five_days_count,ex_top_five_total_pnl,ex_top_five_annualized_pnl_mean_to_stdev,latest_settled_date,proof_id'.split(',')
STRINGS={'date','signal_date','status','basis','start_date','end_date','period_start','period_end','latest_settled_date'}
INTEGERS={'calendar_days','settled_days','ex_top_five_days_count'}
def check(value,message):
    if not value:raise ValueError(message)

def digest(body):return hashlib.sha256(body).hexdigest()

def encoded(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def proved(row):return {**row,'proof_id':digest(encoded(row))}

def csv_bytes(rows,fields):
    stream=io.StringIO(newline='');writer=csv.DictWriter(stream,fieldnames=fields,lineterminator='\n')
    writer.writeheader();writer.writerows(rows);return stream.getvalue().encode()

def read_rows(body,fields):
    reader=csv.DictReader(io.StringIO(body.decode()))
    check(reader.fieldnames==fields,'column/order mismatch')
    rows=[]
    for raw in reader:
        check(set(raw)==set(fields) and all(isinstance(v,str) for v in raw.values()),'malformed row')
        row={k:(v if not v or k in STRINGS or k.endswith('_id') else int(v) if k in INTEGERS else float(v)) for k,v in raw.items()}
        check(all(not isinstance(v,float) or math.isfinite(v) for v in row.values()),'nonfinite value')
        proof=row.pop('proof_id');check(digest(encoded(row))==proof,'row proof mismatch')
        rows.append({**row,'proof_id':proof})
    return rows

def sum_known(rows,key,digits=6):
    values=[r[key] for r in rows if r[key]!='']
    return round(math.fsum(values),digits) if values else ''

def totals(rows):
    placed=sum_known(rows,'placed_mw');awarded=sum_known(rows,'awarded_mw')
    complete=all(r['placed_mw']!='' and r['awarded_mw']!='' for r in rows)
    return dict(calendar_days=len(rows),settled_days=sum(r['status']=='settled' for r in rows),
        placed_mw=placed,awarded_mw=awarded,pending_awarded_mw=sum_known(rows,'pending_awarded_mw'),
        fill_rate=round(awarded/placed,6) if complete and placed else 0. if complete else '')

def ratio(values):
    sd=st.stdev(values) if len(values)>1 else 0
    return round(st.mean(values)/sd*math.sqrt(365),6) if sd else ''

def summary(basis,rows):
    good=[r for r in rows if r['status']=='settled'];pnl=[r['pnl'] for r in good]
    value=dict(basis=basis,start_date=rows[0]['date'],end_date=rows[-1]['date'],**totals(rows))
    value.update({k:'' for k in SUMMARY[9:-1]})
    if not good:return proved(value)
    total=math.fsum(pnl);gross=math.fsum(r['gross_pnl'] for r in good)
    equity=peak=drawdown=0.
    for p in pnl:equity+=p;peak=max(peak,equity);drawdown=min(drawdown,equity-peak)
    ex=sorted(pnl,reverse=True)[5:];losses=-math.fsum(v for v in pnl if v<0)
    downside=math.sqrt(st.mean(min(v,0)**2 for v in pnl))
    value.update(total_pnl=round(total,4),gross_pnl=round(gross,4),costs=round(gross-total,4),
       mean_day_pnl=round(st.mean(pnl),6),median_day_pnl=round(st.median(pnl),4),
       daily_pnl_stdev=round(st.stdev(pnl),6) if len(pnl)>1 else '',annualized_pnl_mean_to_stdev=ratio(pnl),
       worst_day_pnl=min(pnl),pnl_es10=round(st.mean(sorted(pnl)[:math.ceil(len(pnl)/10)]),6),
       max_pnl_drawdown=round(drawdown,4),annualized_zero_target_sortino=round(st.mean(pnl)/downside*math.sqrt(365),6) if downside else '',
       winning_day_fraction=round(sum(v>0 for v in pnl)/len(pnl),6),
       profit_factor=round(math.fsum(v for v in pnl if v>0)/losses,6) if losses else '',
       best_day_fraction_of_total_pnl=round(max(pnl)/total,6) if total else '',
       top_five_days_fraction_of_total_pnl=round(math.fsum(sorted(pnl,reverse=True)[:5])/total,6) if total else '',
       ex_top_five_days_count=len(ex),ex_top_five_total_pnl=round(math.fsum(ex),4),
       ex_top_five_annualized_pnl_mean_to_stdev=ratio(ex) if ex else '',latest_settled_date=good[-1]['date'])
    return proved(value)
