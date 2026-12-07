"""Public aggregate/proof verifier for the NETWORK hypothetical paper arm."""
from pathlib import Path
import argparse,base64,csv,datetime as dt,hashlib,json,math,re
from zoneinfo import ZoneInfo
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN
import recovery_contract

LA=ZoneInfo('America/Los_Angeles');UTC=dt.timezone.utc
SUPPLEMENTAL_DAYS={'2026-11-17','2026-12-01'}
def require(ok,message):
    if not ok:raise ValueError(message)
def read(p):return json.loads(Path(p).read_text())
def rows(p):return list(csv.DictReader(Path(p).open(newline='')))
def finite(v):
    x=float(v);require(math.isfinite(x),'Nonfinite NETWORK financial value');return x
def close(a,b):return abs(float(a)-float(b))<1e-6

def current_freshness(pub,daily,bounds,proofs,first,start,last_bid,current):
    """Check live decisions and disclose independently verified historical gaps."""
    local=current.astimezone(LA)
    due=min(local.date() if local.time().replace(tzinfo=None)>=dt.time(10)
            else local.date()-dt.timedelta(days=1), dt.date.fromisoformat(last_bid))
    data={r['date']:r for r in daily}; prices={b['date']:b for b in bounds}
    require(len(data)==len(daily) and len(prices)==len(bounds),'Duplicate current record day')
    gaps={}
    automatic={day for day,bound in prices.items() if day>=recovery_contract.FIRST
               and bound.get('evidence')=='historical_reconstruction' and bound['net_lower']!=''}
    for day in sorted(SUPPLEMENTAL_DAYS|automatic):
        bid=str(dt.date.fromisoformat(day)-dt.timedelta(days=1))
        row,bound=data.get(day),prices.get(day)
        if not row or not bound or row.get('signal_date')!=bid or row.get('decision_proof_id') or bid in proofs:
            continue
        reconstructed=(row['status'] in ('settled','priced_bounded') and
                       bound.get('evidence')=='historical_reconstruction' and bound['net_lower']!='')
        old_disclosed=(day=='2026-11-17' and row['status']=='missing_decision' and bound['net_lower']=='')
        if reconstructed or old_disclosed:
            gaps[day]={'bid_day':bid,'operating_day':day,'precutoff_decision':'missing','record':row['status']}
    gap_bids={gap['bid_day'] for gap in gaps.values()}
    require(pub.get('state') in ('OBSERVING','ACTION_REQUIRED') and not pub.get('blocked_error_type'),
            'Unexpected or blocked publication state')
    if pub['state']=='ACTION_REQUIRED':require(gaps,'Unexplained publication action required')
    begin=dt.date.fromisoformat(start)
    for i in range(max(0,(due-begin).days+1)):
        day=str(begin+dt.timedelta(days=i))
        if day in gap_bids:continue
        require(proofs.get(day) is True,'Missing or late current decision proof')
    for row in daily:
        if (row['date']>=first and row['status'] in ('missing_decision','excluded_late_evidence')
                and row.get('signal_date') and dt.date.fromisoformat(row['signal_date'])<=due):
            require(row['date'] in gaps,'Additional missing or late decision')
    mature=local.date()-dt.timedelta(days=1 if local.time().replace(tzinfo=None)>=dt.time(15,15) else 2)
    mature=min(mature,dt.date.fromisoformat(last_bid)+dt.timedelta(days=1))
    first_day=dt.date.fromisoformat(first)
    for i in range(max(0,(mature-first_day).days+1)):
        day=str(first_day+dt.timedelta(days=i));row=data.get(day);bound=prices.get(day)
        require(row is not None and bound is not None,'Missing mature record')
        if day in gaps and row['status']=='missing_decision':continue
        require(bound['net_lower']!='','Mature result remains unverified')
    age=(current-dt.datetime.fromisoformat(pub['generated_utc'])).total_seconds()
    require(-300<=age<36*3600,'Publisher stale or timestamp in future')
    return {'status':'current_with_disclosed_gap' if gaps else 'current','historical_gaps':list(gaps.values())}


def mdd(values):
    total=peak=worst=0.
    for x in values:total+=x;peak=max(peak,total);worst=max(worst,peak-total)
    return worst

def token_verify_network(proof,root):
    from verify import freeze_verify
    c=proof['commitment'];signed=base64.b64decode(proof['signed_bytes_b64'],validate=True);imprint=hashlib.sha256(signed).hexdigest()
    require(json.loads(signed)==c and c['schema']=='network-commitment-v1' and c['strategy']=='NETWORK','NETWORK signed identity')
    allowed={'schema','strategy','bid_day','operating_day','generated_utc','latest_input_received_utc','deadline_utc','release_sha256','recipe_sha256','orders_sha256','inputs_sha256','roster_state_sha256','submitted_leg_mwh','orders_are_private','actual_market_orders_submitted'}
    require(set(c)==allowed and c['orders_are_private'] is True and c['actual_market_orders_submitted'] is False,'NETWORK commitment fields')
    require(0<=c['submitted_leg_mwh']<=4800 and c['submitted_leg_mwh']==int(c['submitted_leg_mwh']) and c['submitted_leg_mwh']%5==0,'NETWORK submitted exposure')
    deadline=dt.datetime.combine(dt.date.fromisoformat(c['bid_day']),dt.time(9,55),LA).astimezone(UTC)
    require(dt.datetime.fromisoformat(c['deadline_utc'])==deadline and c['operating_day']==str(dt.date.fromisoformat(c['bid_day'])+dt.timedelta(days=1)),'NETWORK cutoff/date drift')
    require(proof['timestamp']['imprint_sha256']==imprint,'NETWORK token imprint')
    actual=freeze_verify({'signed_bytes_b64':proof['signed_bytes_b64'],'imprint_sha256':imprint,'timestamp':proof['timestamp']},Path(root))
    times=[dt.datetime.fromisoformat(c[k]) for k in ['generated_utc','latest_input_received_utc']]+[dt.datetime.fromisoformat(proof['finished_utc']),dt.datetime.fromisoformat(proof['timestamp']['received_utc']),actual]
    admissible=all(t<=deadline for t in times) and times[1]<=times[0] and times[0]<=actual+dt.timedelta(seconds=1) and actual<=times[3]<=times[2]
    require(admissible==proof['admissible'],'NETWORK admissibility mismatch')
    return imprint,admissible

def verify(root,require_current=False,current=None):
    """Verify both compact view and the complete independently checked ledger."""
    import cost_view, priced_records, shutil, tempfile
    root = Path(root)
    require((root/'data/docs/fees.md').read_text(encoding='utf-8') == cost_view.fee_document(),
            'Fee disclosure differs from reporting policy')
    detail = read(root/'proof/core/report-detail.json')
    require(set(detail) == {'schema', 'tables'} and
            detail['schema'] == 'compact-report-detail-v1' and
            set(detail['tables']) == {'daily.csv','weekly.csv','monthly.csv','summary.csv'},
            'Compact reporting evidence is malformed')
    full = {}
    for name, raw in detail['tables'].items():
        require(isinstance(raw, str), 'Compact reporting ledger is malformed')
        fields = (priced_records.DAILY if name == 'daily.csv' else
                  priced_records.SUMMARY if name == 'summary.csv' else priced_records.PERIOD)
        full[name] = priced_records.read_rows(raw.encode(), fields)
    first=read(root/'data/core/publication.json')['first_operating_day']
    for name, payload in cost_view.project(root,full,first).items():
        require((root/'data/core'/name).read_bytes() == payload,
                'Fee-only report differs from audited inputs')
    with tempfile.TemporaryDirectory(prefix='caiso-report-verification-') as tmp:
        clone = Path(tmp)/'record'
        shutil.copytree(root, clone, ignore=shutil.ignore_patterns('.git','__pycache__'))
        for name, raw in detail['tables'].items():
            (clone/'data/core'/name).write_text(raw)
        result=_verify_expanded(clone,require_current,current)
    if require_current:
        now=current or dt.datetime.now(UTC);local=now.astimezone(LA)
        mature=local.date()-dt.timedelta(days=1 if local.time().replace(tzinfo=None)>=dt.time(15,15) else 2)
        for row in rows(root/'data/core/daily.csv'):
            require(row['status']!='fee_pending' or dt.date.fromisoformat(row['date'])>mature,
                    'A mature fee-only result has no verified fee rate')
    return result

def _verify_expanded(root,require_current=False,current=None):
    from records import read_rows,SUMMARY,summary
    import priced_records
    root=Path(root);current=current or dt.datetime.now(UTC);folder=root/'data/core'
    required={'daily.csv','weekly.csv','monthly.csv','summary.csv','metrics_bounds.csv','source_anchor.json','publication.json'}
    require({p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()}==required,'NETWORK unexpected or missing record file')
    for p in (root/'proof/core').rglob('*'):
        if p.is_file():require(p.name in ['programme.json','history.json','identity.json','strict-awards.json','ranges.json','sizing-amendment.json','retrospective10.json','report-detail.json','cost-model.json','history10-aggregate.json'] and p.parent==root/'proof/core' or bool(re.fullmatch(r'(commitments|settlements)/\d{4}-\d{2}-\d{2}\.json',p.relative_to(root/'proof/core').as_posix())) or p.relative_to(root/'proof/core').as_posix() in {'historical/'+day+'.json' for day in SUPPLEMENTAL_DAYS} or bool(re.fullmatch(r'historical/(?:2026-10-(?:2[2-9]|3[01])|2026-11-(?:0[1-9]|1[0-5]))\.json',p.relative_to(root/'proof/core').as_posix())) or recovery_contract.day_from_path(p.relative_to(root/'proof/core').as_posix()),'NETWORK unexpected proof file')
    anchor=read(folder/'source_anchor.json');pub=read(folder/'publication.json');programme=read(root/'proof/core/programme.json')
    require(anchor['strategy']==pub['strategy']=='paper' and programme['strategy']=='NETWORK','NETWORK identity drift')
    require(anchor['quantity_multiplier']==10 and anchor['per_leg_mw']==10 and programme['per_leg_mw']==programme['quantity_multiplier']==5 and programme['funded_trading_enabled'] is False,'NETWORK mode or sizing changed')
    import version_router, history_projection10
    from verify import freeze_verify
    amendment=read(root/'proof/core/sizing-amendment.json')
    signed_amendment=json.loads(base64.b64decode(amendment['freeze_proof']['signed_bytes_b64'],validate=True))
    require(signed_amendment=={k:v for k,v in amendment.items() if k!='freeze_proof'},'Signed amendment differs')
    amendment_time=freeze_verify(amendment['freeze_proof'],root)
    require(amendment['parent_programme_sha256']==hashlib.sha256((root/'proof/core/programme.json').read_bytes()).hexdigest() and amendment['parent_release_sha256']==programme['release_sha256'] and amendment['parent_recipe_sha256']==programme['recipe_sha256'] and amendment['per_leg_mw']==amendment['quantity_multiplier']==10,'Amendment parent or quantity differs')
    require(amendment['history10_sha256']==anchor['source_history_sha256'] and amendment['history10_audit_sha256']==anchor['source_audit_sha256'] and amendment['retrospective_projection_sha256']==hashlib.sha256((root/'proof/core/retrospective10.json').read_bytes()).hexdigest(),'Amendment data binding differs')
    first_deadline=dt.datetime.combine(dt.date.fromisoformat(amendment['first_bid_day']),dt.time(9,55),LA)
    require(amendment_time<=first_deadline,'Amendment timestamp late')
    projection=read(root/'proof/core/retrospective10.json')
    require(projection['schema']=='retrospective-hypothetical-sizing-v1' and projection['multiplier']==2 and projection['parent_programme_sha256']==amendment['parent_programme_sha256'] and projection['audit_sha256']==anchor['source_audit_sha256'],'Retrospective sizing provenance differs')
    require(anchor['historical_evidence']=='post_selection_historical_model','NETWORK history mislabeled')
    require(anchor['costs']['base_per_cleared_leg_mwh']==.2216 and anchor['costs']['stress_per_cleared_leg_mwh']==.6,'NETWORK fee line changed')
    require(anchor['costs']==programme['costs'] and anchor['costs']['per_positive_submitted_segment']==.005 and anchor['costs']['fixed_daily_overhead']=='18000/365' and anchor['costs']['modeled_impact_in_each']==.1 and anchor['costs']['hourly_net_demand']==.6 and anchor['costs']['hourly_net_supply']=='0.60 before 2026-05-01; 3.00 thereafter','NETWORK cost assumptions drift')
    require(anchor['recipe_sha256']==programme['recipe_sha256'],'NETWORK recipe mismatch')
    daily=priced_records.read_rows((folder/'daily.csv').read_bytes(),priced_records.DAILY)
    bounds=read(root/'proof/core/ranges.json')
    strict=read(root/'proof/core/strict-awards.json')
    require(set(strict)=={'method','actual_awards','history_sha256','historical_audit_sha256','days'}
            and strict['method']==priced_records.METHOD and strict['actual_awards'] is False
            and strict['history_sha256']==anchor['source_history_sha256']
            and strict['historical_audit_sha256']==amendment['strict10_sha256'],
            'CORE strict-clear proof identity mismatch')
    require(set(strict['days'])=={b['date'] for b in bounds if b['unknown_award_leg_hours'] not in ('','0','0.0')},
            'CORE strict-clear proof inventory mismatch')
    require([r['date'] for r in daily]==[r['date'] for r in bounds],'NETWORK daily/bounds mismatch')
    require(len({r['date'] for r in daily})==len(daily),'NETWORK duplicate date')
    # Independently recompute the explicitly named no-award scenario and
    # conservative cumulative bounds. Do not turn an unresolved award into a
    # verified settlement or skip an unpriced day.
    cohort=anchor.get('first_operating_day') or '9999-12-31'
    lo_total=hi_total=scenario_total=scenario_peak=Decimal(0)
    coverage=True; prior=None; unit=Decimal('0.0001')
    for day,bound in zip(daily,bounds):
        date=day['date']
        require(prior is None or dt.date.fromisoformat(date)==dt.date.fromisoformat(prior)+dt.timedelta(days=1),'Cumulative date coverage has a gap')
        if prior is None or prior<cohort<=date:
            lo_total=hi_total=scenario_total=scenario_peak=Decimal(0); coverage=True
        if bound['net_lower']=='' or bound['net_upper']=='' or day['strict_net_pnl']=='':coverage=False
        if coverage:
            lower=Decimal(bound['net_lower']);upper=Decimal(bound['net_upper'])
            value=Decimal(str(day['strict_net_pnl']));tolerance=Decimal('0.0000001')
            require(lower-tolerance<=value<=upper+tolerance,'Scenario outside daily bounds')
            lo_total+=lower;hi_total+=upper;scenario_total+=value;scenario_peak=max(scenario_peak,scenario_total)
            for key,expected_value in [('cumulative_net_lower',lo_total.quantize(unit,rounding=ROUND_FLOOR)),('cumulative_net_upper',hi_total.quantize(unit,rounding=ROUND_CEILING)),('strict_cumulative_net_pnl',scenario_total.quantize(unit,rounding=ROUND_HALF_EVEN)),('strict_pnl_drawdown',(scenario_total-scenario_peak).quantize(unit,rounding=ROUND_HALF_EVEN))]:
                require(day[key]!='' and Decimal(str(day[key]))==expected_value,'Cumulative scenario differs')
        else:
            require(all(day[key]=='' for key in priced_records.CUMULATIVE_FIELDS),'Missing result skipped in cumulative scenario')
        prior=date
    historical=[b for b in bounds if b['evidence']=='post_selection_historical_model']
    expected=[(dt.date(2024,1,1)+dt.timedelta(days=i)).isoformat() for i in range(1025)]
    require([r['date'] for r in historical]==expected,'NETWORK historical coverage changed')
    recovery_dates=[(dt.date(2026,10,22)+dt.timedelta(days=i)).isoformat() for i in range(7)]
    recovery=[b for b in bounds if b['evidence']=='historical_reconstruction' and b['date'] in recovery_dates]
    require([r['date'] for r in recovery]==recovery_dates,'NETWORK reconstructed historical coverage changed')
    automatic_files={day for path in (root/'proof/core/historical').glob('*.json')
                     if (day:=recovery_contract.day_from_path('historical/'+path.name))}
    require(automatic_files=={b['date'] for b in bounds if b['date']>=recovery_contract.FIRST
                              and b['evidence']=='historical_reconstruction' and b['net_lower']!=''},
            'Automatic historical proof and row inventories differ')
    for cost,fields in [('stress',['net_lower','net_upper']),('base',['base_net_lower','base_net_upper'])]:
        actual=[math.fsum(finite(b[field]) for b in historical) for field in fields]
        require(all(close(x,y) for x,y in zip(actual,anchor['historical_'+cost+'_net'])),'NETWORK historical total drift')
    first=anchor.get('first_operating_day') or '9999-12-31'
    if not anchor.get('first_operating_day'):require(len(daily)==1025 and len(bounds)==1025,'NETWORK prospective data before programme activation')
    cl=ch=pl=ph=dl=dh=0.;bounded=True;prev=None
    daily_drawdown_low=daily_drawdown_high=Decimal(0)
    for d,b in zip(daily,bounds):
        proof = strict['days'].get(d['date'])
        if proof is not None:
            require(set(proof)=={'settlement_proof_id','scenario'} and
                    proof['settlement_proof_id']==d['settlement_proof_id'] and
                    bool(re.fullmatch('[0-9a-f]{64}',d['settlement_proof_id'])),
                    'CORE strict-clear settlement binding mismatch')
        require(d == priced_records.daily_record(d, b, proof['scenario'] if proof else None, amendment['first_bid_day']),
                'CORE daily bounds or strict scenario differ')
        require(d['date'] in expected or d['date'] in recovery_dates or anchor.get('first_operating_day') and first<=d['date']<=programme['last_operating_day'],'NETWORK date outside registered cohorts')
        historical_post_start=d['date']>=first and b['evidence'] in ('historical_reconstruction','historical_reconstruction_network_fallback')
        if historical_post_start:
            require(('2026-10-29'<=d['date']<='2026-11-15' or d['date'] in SUPPLEMENTAL_DAYS and b['evidence']=='historical_reconstruction' or d['date'] in automatic_files)
                    and dt.date.fromisoformat(d['date'])<current.astimezone(LA).date(),'NETWORK retrospective date not authorized or incomplete')
            require(d['decision_proof_id']=='' and not (root/'proof/core/commitments'/(d['signal_date']+'.json')).exists(),'Retrospective row has a prospective commitment')
            require(b['net_lower']!='','NETWORK unverified retrospective row')
        else:
            expected_evidence='prospective_paper' if d['date']>=first else 'historical_reconstruction' if d['date'] in recovery_dates else 'post_selection_historical_model'
            require(b['evidence']==expected_evidence,'NETWORK evidence/date mismatch')
        require(d['signal_date']==str(dt.date.fromisoformat(d['date'])-dt.timedelta(days=1)),'NETWORK signal date')
        if prev is None or prev<first<=d['date']:
            cl=ch=pl=ph=dl=dh=0.;bounded=True
            daily_drawdown_low=daily_drawdown_high=Decimal(0)
        if b['net_lower']=='':
            bounded=False
            require(d['pnl']==d['gross_pnl']==d['awarded_mw']==d['settlement_proof_id']=='' and d['status']!='settled','NETWORK unverified point financial value')
            require(all(b[k]=='' for k in ['net_upper','base_net_lower','base_net_upper','gross_lower','gross_upper','cleared_leg_mwh_lower','cleared_leg_mwh_upper','unknown_award_leg_hours']),'NETWORK unverified partial financial bounds')
        else:
            require(all(b[k]!='' for k in ['net_upper','base_net_lower','base_net_upper','gross_lower','gross_upper','cleared_leg_mwh_lower','cleared_leg_mwh_upper','unknown_award_leg_hours']),'NETWORK partial bounds')
            if bounded:
                unit=Decimal('0.0001')
                low=Decimal(b['net_lower']).quantize(unit,rounding=ROUND_HALF_EVEN)
                high=Decimal(b['net_upper']).quantize(unit,rounding=ROUND_HALF_EVEN)
                daily_drawdown_low=min(Decimal(0),daily_drawdown_low+low)
                daily_drawdown_high=min(Decimal(0),daily_drawdown_high+high)
                if daily_drawdown_low==daily_drawdown_high:
                    require(d['pnl_drawdown']!='' and Decimal(str(d['pnl_drawdown']))==daily_drawdown_low,'NETWORK identified daily drawdown differs')
                else:
                    require(d['pnl_drawdown']=='','NETWORK uncertain daily drawdown shown as point')
            for lo,hi in [('net_lower','net_upper'),('base_net_lower','base_net_upper'),('gross_lower','gross_upper'),('cleared_leg_mwh_lower','cleared_leg_mwh_upper')]:require(finite(b[lo])<=finite(b[hi])+1e-8,'NETWORK inverted bounds')
            unknown=finite(b['unknown_award_leg_hours']);require(unknown>=0 and unknown==int(unknown),'NETWORK invalid equality count')
            if unknown:
                require(d['pnl']==d['gross_pnl']==d['awarded_mw']=='','NETWORK unknown awards shown as points')
                require(d['status']=='priced_bounded','NETWORK equality status')
            else:
                require(d['status']=='settled' and abs(finite(d['pnl'])-finite(b['net_lower']))<=.000051,'NETWORK identified cash differs')
                require(abs(finite(d['gross_pnl'])-finite(b['gross_lower']))<=.000051,'NETWORK gross differs')
                require(close(d['awarded_mw'],b['cleared_leg_mwh_lower']),'NETWORK cleared volume differs')
            if bounded:
                cl+=finite(b['net_lower']);ch+=finite(b['net_upper']);pl=max(pl,cl);ph=max(ph,ch);dl=max(dl,ph-ch);dh=max(dh,pl-cl)
                for field,val in [('cumulative_net_lower',cl),('cumulative_net_upper',ch),('max_drawdown_lower_to_date',dl),('max_drawdown_upper_to_date',dh)]:require(close(b[field],val),'NETWORK cumulative bound drift')
        if not bounded:require(all(b[k]=='' for k in ['cumulative_net_lower','cumulative_net_upper','max_drawdown_lower_to_date','max_drawdown_upper_to_date']),'NETWORK missing date silently skipped')
        if (d['date'] in recovery_dates or historical_post_start) and b['net_lower']!='':
            receipt=read(root/'proof/core/historical'/(d['date']+'.json'))
            require(receipt['verified'] is True and receipt['evidence']==b['evidence'] and receipt['precutoff_proof'] is False and receipt['funded_trades'] is False,'NETWORK historical evidence label')
            if b['evidence']=='historical_reconstruction_network_fallback':
                require(receipt.get('network_input_mode')=='frozen_rtm_constraint_coverage_fallback' and receipt.get('required_rtm_constraint_hours')==6 and isinstance(receipt.get('full_rtm_constraint_hours'),int) and 0<=receipt['full_rtm_constraint_hours']<6 and bool(re.fullmatch('[0-9a-f]{64}',receipt.get('fallback_source_sha256',''))),'NETWORK fallback evidence missing')
            require(receipt['operating_day']==d['date'],'NETWORK historical source qualification')
            require(receipt['independent_receipt_sha256']==d['settlement_proof_id'],'NETWORK historical independent receipt binding')
            require(all(re.fullmatch('[0-9a-f]{64}',receipt.get(k,'')) for k in ['private_audit_sha256','private_input_sha256','independent_receipt_sha256']),'NETWORK historical receipt hash')
            if receipt.get('no_bid') is True:
                require(finite(b['submitted_leg_mwh'])==0 and finite(b['cleared_leg_mwh_lower'])==finite(b['cleared_leg_mwh_upper'])==0 and not receipt['raw_zip_hashes'] and receipt['four_distinct_fmm_intervals'] is None,'NETWORK no-bid source qualification')
                def hours(date):
                    begin=dt.datetime.combine(date,dt.time(),LA).astimezone(UTC)
                    end=dt.datetime.combine(date+dt.timedelta(days=1),dt.time(),LA).astimezone(UTC)
                    return int((end-begin).total_seconds()/3600)
                op_date=dt.date.fromisoformat(d['date'])
                require(hours(op_date)!=24 or hours(op_date-dt.timedelta(days=1))!=24,'NETWORK no-bid calendar mismatch')
            else:
                require(receipt['four_distinct_fmm_intervals'] is True and len(receipt['raw_zip_hashes'])==(4 if d['date'] in SUPPLEMENTAL_DAYS|automatic_files else 2) and all(re.fullmatch('[0-9a-f]{64}',h) for h in receipt['raw_zip_hashes']),'NETWORK historical price source hashes')
            require(hashlib.sha256(''.join(receipt['raw_zip_hashes']).encode()).hexdigest()==d['source_proof_id'],'NETWORK historical source proof mismatch')
            parent={**receipt['cash'],'evidence':receipt['evidence'],'settlement_proof_id':receipt['independent_receipt_sha256']}
            if d['date'] in automatic_files:
                require(recovery_contract.qualifies(receipt,d['date'],current)
                        and d['sizing_basis']=='historical_reconstruction','Automatic historical proof failed qualification')
                scaled=parent
            elif d['date'] in SUPPLEMENTAL_DAYS:
                require(receipt.get('per_leg_mw')==10 and receipt.get('independent_source_captures')==2 and receipt.get('historical_prebid_input_proven') is False and d['sizing_basis']=='historical_reconstruction','NETWORK supplemental historical qualification missing')
                if d['date']=='2026-12-01':
                    prep=dt.datetime.fromisoformat(receipt['prepared_utc'])
                    latest=dt.datetime.fromisoformat(receipt['latest_input_received_utc'])
                    bid=dt.date.fromisoformat(d['signal_date'])
                    op=dt.date.fromisoformat(d['date'])
                    require(dt.datetime.combine(bid,dt.time(9,55),LA)<prep<dt.datetime.combine(op,dt.time(),LA)
                            and latest<=prep,'Historical reconstruction timing differs')
                scaled=parent
            else:
                require(d['date'] in projection['days'],'Missing retrospective sizing projection')
                scaled=history_projection10.verify_day(parent,receipt,projection['days'][d['date']])
            require(all(close(scaled[k],b[col]) for col,k in [('net_lower','stress_cash_low'),('net_upper','stress_cash_high'),('base_net_lower','base_cash_low'),('base_net_upper','base_cash_high'),('gross_lower','gross_low'),('gross_upper','gross_high'),('cleared_leg_mwh_lower','cleared_mwh_low'),('cleared_leg_mwh_upper','cleared_mwh_high'),('submitted_leg_mwh','submitted_mwh'),('unknown_award_leg_hours','unknown_leg_hours')]),'NETWORK historical projected cash differs from receipt')
        if d['date']>=first and not historical_post_start:
            require(b['evidence']=='prospective_paper','NETWORK prospective label')
            if b['net_lower']!='':
                require(dt.date.fromisoformat(d['date'])<current.astimezone(LA).date(),'Premature NETWORK result')
                receipt=read(root/'proof/core/settlements'/(d['date']+'.json'))
                require(receipt.get('verified') is True and receipt['decision_proof_id']==d['decision_proof_id'] and receipt['score_sha256']==d['settlement_proof_id'] and receipt['source_proof_id']==d['source_proof_id'],'NETWORK receipt binding')
                require(receipt.get('four_distinct_finite_fmm_intervals') is True and receipt.get('funded_trades') is False,'NETWORK independent interval/execution qualification missing')
                hashes=receipt.get('independent_official_source_hashes',[])
                require((finite(b['submitted_leg_mwh'])==0 or len(hashes)>=4) and all(re.fullmatch('[0-9a-f]{64}',h) for h in hashes),'NETWORK official source receipt hashes missing')
                require(all(re.fullmatch('[0-9a-f]{64}',receipt.get(k,'')) for k in ['private_receipt_sha256','verification_policy_sha256','score_inputs_sha256']),'NETWORK protected evidence hashes missing')
                require(all(close(receipt['cash'][k],b[col]) for col,k in [('net_lower','stress_cash_low'),('net_upper','stress_cash_high'),('base_net_lower','base_cash_low'),('base_net_upper','base_cash_high'),('gross_lower','gross_low'),('gross_upper','gross_high'),('cleared_leg_mwh_lower','cleared_mwh_low'),('cleared_leg_mwh_upper','cleared_mwh_high'),('submitted_leg_mwh','submitted_mwh'),('unknown_award_leg_hours','unknown_leg_hours')]),'NETWORK published cash differs from receipt')
        prev=d['date']
    summaries=priced_records.read_rows((folder/'summary.csv').read_bytes(),priced_records.SUMMARY)
    covered_dates=[r['date'] for r in daily if r['status'] in ('settled','priced_bounded')]
    latest=max(covered_dates)
    years=sorted({r['date'][:4] for r in daily if r['date']<=latest})
    expected_summary=[]
    for year in years:
        part=[r for r in daily if r['date'].startswith(year) and r['date']<=latest]
        if any(r['status'] in ('settled','priced_bounded') for r in part):
            expected_summary.append(priced_records.summary_record('year_'+year,part))
    require(summaries==expected_summary,'NETWORK summary dates or metrics differ')
    for grain in ('weekly','monthly'):
        periods=priced_records.read_rows((folder/(grain+'.csv')).read_bytes(),priced_records.PERIOD)
        require(periods==priced_records.period_records(daily,first,grain),
                'CORE period totals, dates or coverage differ')
    from verify import bound_metrics
    actual={(r['basis'],r['metric']):r for r in rows(folder/'metrics_bounds.csv')};expected={}
    for period in ['ALL','2024','2025','2026']:
        selected=[r for r in historical if period=='ALL' or r['date'].startswith(period)]
        for cost in ['base','stress']:
            mapped=[{**r,'net_lower':r['base_net_lower'],'net_upper':r['base_net_upper']} if cost=='base' else r for r in selected]
            metrics=bound_metrics(mapped,False)
            if metrics['net_cash'][0]>0:metrics['MDD_to_net']=[metrics['max_drawdown'][0]/metrics['net_cash'][1],metrics['max_drawdown'][1]/metrics['net_cash'][0]]
            for key,pair in metrics.items():expected[('historical_'+period+'_'+cost,key)]=pair
    require(set(actual)==set(expected),'NETWORK historical metric inventory differs')
    for key,pair in expected.items():require(all((x=='' and actual[key][end]=='') or x!='' and close(x,actual[key][end]) for x,end in zip(pair,['lower','upper'])),'NETWORK aggregate metric differs')
    for p in list(folder.rglob('*'))+list((root/'proof/core').rglob('*')):
        if p.is_file():
            text=p.read_text()
            require(not re.search(r'\bCONGESTION\d+\b',text,re.I) and 'hc-ping.com' not in text and 'PRIVATE KEY' not in text,'NETWORK name/privacy violation')
    proofs={};freeze_time=None;freeze_content=None
    if programme.get('first_bid_day'):
        from verify import freeze_verify
        require(bool(programme.get('freeze_proof')),'NETWORK programme freeze proof missing')
        freeze_time=freeze_verify(programme['freeze_proof'],root)
        freeze_content=json.loads(base64.b64decode(programme['freeze_proof']['signed_bytes_b64'],validate=True))
        for key in ['strategy','recipe_sha256','release_sha256','first_bid_day','first_operating_day','last_bid_day','last_operating_day','costs','funded_trading_enabled','quantity_multiplier','per_leg_mw','sizing_amendment']:require(freeze_content[key]==programme[key],'NETWORK programme signed content differs')
        require(programme['first_operating_day']==str(dt.date.fromisoformat(programme['first_bid_day'])+dt.timedelta(days=1)) and programme['last_operating_day']==str(dt.date.fromisoformat(programme['last_bid_day'])+dt.timedelta(days=1)),'NETWORK programme calendar mismatch')
    for p in (root/'proof/core/commitments').glob('*.json'):
        proof=read(p);imprint,admissible=token_verify_network(proof,root);c=proof['commitment'];proofs[c['bid_day']]=admissible
        require(c['strategy']=='NETWORK' and freeze_time is not None and freeze_time<=dt.datetime.fromisoformat(c['generated_utc']),'NETWORK commitment identity')
        version_router.select(c,programme,signed_amendment,amendment_time.isoformat())
        require(any(d['signal_date']==c['bid_day'] and d['decision_proof_id']==imprint for d in daily),'NETWORK decision not in daily record')
        if not admissible:require(all(d['pnl']==d['gross_pnl']==d['settlement_proof_id']=='' and d['status']=='excluded_late_evidence' for d in daily if d['signal_date']==c['bid_day']),'NETWORK inadmissible decision scored')
    freshness=({'status':'not_checked'} if not require_current else
               current_freshness(pub,daily,bounds,proofs,first,
                                 amendment['first_bid_day'],amendment['last_bid_day'],current))
    return {'ok':True,'strategy':'CORE','signed_strategy':'NETWORK','historical_days':1025,'reconstruction_days':sum(b['evidence'].startswith('historical_reconstruction') for b in bounds),'prospective_days':sum(b['evidence']=='prospective_paper' for b in bounds),'state':pub['state'],'verified_tokens':len(proofs),'freshness':freshness}

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--root',default=str(Path(__file__).resolve().parents[1]));a.add_argument('--require-current',action='store_true');args=a.parse_args();print(json.dumps(verify(args.root,args.require_current)))


