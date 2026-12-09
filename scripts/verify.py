"""NETWORK-only aggregate/proof verifier. No trading signal code."""
from pathlib import Path
import argparse,base64,datetime as dt,hashlib,json,math,re,ssl,subprocess,tempfile
from decimal import Decimal,ROUND_CEILING
from zoneinfo import ZoneInfo
from records import *
IDENTITY_SHA='e6474569851d971ea21e1f57abb6cea536e1bc72d0612eb01eedca3b682ca27a'
LA=ZoneInfo('America/Los_Angeles');UTC=dt.timezone.utc
def parse_stamp(text):
    text=text.replace(' GMT','');match=re.search(r'(\d\d:\d\d:\d\d)(\.\d+)?',text)
    fraction=match.group(2) or ''
    base=dt.datetime.strptime(text.replace(fraction,'',1) if fraction else text,'%b %d %H:%M:%S %Y').replace(tzinfo=UTC)
    micro=int((Decimal(fraction)*1000000).to_integral_value(rounding=ROUND_CEILING)) if fraction else 0
    return base+dt.timedelta(microseconds=micro)

def freeze_verify(fp,root):
    signed=base64.b64decode(fp['signed_bytes_b64'],validate=True)
    check(digest(signed)==fp['imprint_sha256'],'programme freeze binding differs')
    t=fp['timestamp'];token=base64.b64decode(t['token_b64'],validate=True)
    check(digest(token)==t['token_sha256'],'programme token hash differs')
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp)/'token.tsr';p.write_bytes(token)
        args=['openssl','ts','-verify','-digest',fp['imprint_sha256'],'-in',str(p)]
        if t['authority']=='freetsa':args+=['-CAfile',str(root/'proof/tsa/freetsa_cacert.pem'),'-untrusted',str(root/'proof/tsa/freetsa_tsa.crt')]
        else:
            check(t['authority']=='digicert','unknown programme TSA');ca=Path(temp)/'ca.pem'
            ca.write_text(''.join(ssl.DER_cert_to_PEM_cert(x) for x in ssl.create_default_context().get_ca_certs(binary_form=True)))
            args+=['-CAfile',str(ca)]
        v=subprocess.run(args,capture_output=True,text=True);check(v.returncode==0,'programme timestamp signature invalid')
        reply=subprocess.run(['openssl','ts','-reply','-in',str(p),'-text'],capture_output=True,text=True,check=True).stdout
        actual=parse_stamp(re.search(r'^Time stamp: (.+)$',reply,re.M).group(1))
        check(actual==dt.datetime.fromisoformat(t['token_time_utc']),'programme timestamp differs')
    return actual

def bound_metrics(rows,historical=False):
    lo=[float(r['net_lower']) for r in rows];hi=[float(r['net_upper']) for r in rows];n=len(lo)
    cash=[math.fsum(lo),math.fsum(hi)];vl=math.fsum(float(r['cleared_leg_mwh_lower']) for r in rows);vh=math.fsum(float(r['cleared_leg_mwh_upper']) for r in rows)
    def ratio(a,b,c,d):
        return [min(a/c,a/d,b/c,b/d),max(a/c,a/d,b/c,b/d)] if c>0 else ['','']
    def dd(x):
        total=peak=result=0.
        for v in x:total+=v;peak=max(peak,total);result=max(result,peak-total)
        return result
    sharp=['','']
    if n>1:
        mid=[(a+b)/2 for a,b in zip(lo,hi)];radius=math.sqrt(math.fsum(((b-a)/2)**2 for a,b in zip(lo,hi))/(n-1));sd=st.stdev(mid);sl=max(0,sd-radius);su=sd+radius
        if historical:
            # Minimum sample variance over daily award boxes: projection onto
            # the nearest common centre. Maximum uses a conservative norm bound.
            left,right=min(lo),max(hi)
            for _ in range(100):
                m=(left+right)/2;residual=math.fsum(min(max(m,a),b)-m for a,b in zip(lo,hi))
                if residual>0:left=m
                else:right=m
            centre=(left+right)/2;sl=math.sqrt(math.fsum((min(max(centre,a),b)-centre)**2 for a,b in zip(lo,hi))/(n-1))
        if sl>0:sharp=[min(cash[0]/n/sl,cash[0]/n/su,cash[1]/n/sl,cash[1]/n/su)*math.sqrt(365),max(cash[0]/n/sl,cash[0]/n/su,cash[1]/n/sl,cash[1]/n/su)*math.sqrt(365)]
    k=max(1,math.ceil(n*.05));out={'net_cash':cash,'Sharpe':sharp,'net_per_cleared_leg_MWh':ratio(*cash,vl,vh),'ES5_loss':[-st.mean(sorted(hi)[:k]),-st.mean(sorted(lo)[:k])],'max_drawdown':[dd(hi),dd(lo)],'worst_day':[min(lo),min(hi)]}
    if historical:
        months={}
        for r in rows:
            v=months.setdefault(r['date'][:7],[0.,0.]);v[0]+=float(r['net_lower']);v[1]+=float(r['net_upper'])
        out.update(gross_cash=[math.fsum(float(r['gross_lower']) for r in rows),math.fsum(float(r['gross_upper']) for r in rows)],cleared_leg_MWh=[vl,vh],positive_day_share=[sum(v>0 for v in lo)/n,sum(v>0 for v in hi)/n],positive_months=[sum(v[0]>0 for v in months.values()),sum(v[1]>0 for v in months.values())],top_five_day_share=ratio(math.fsum(sorted(lo)[-5:]),math.fsum(sorted(hi)[-5:]),*cash))
    return out

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def require(ok,message):
    if not ok:raise ValueError(message)

def investor_files():
    """Exact reviewed document and aggregate asset digests."""
    return {'README.md': '92ab314d227019f967782a572947e3c752c4557794c291fb27a3f20656b274f3', 'data/docs/assets/caiso-historical-performance-data.csv': '8b06a7805da555caeeb775833d42b95222995836bf265629f6fd7a4fcffcb368', 'data/docs/assets/caiso-historical-performance.png': 'b5ee563e2dc5840cb7eb0babcfc02e73cc02eb3c3b5c872ac490f4a90f120507', 'data/docs/assets/snapshot-2026-11-18/README.md': '8156200955b2106c468409fd72d9b47ca7f7a6170d1887d45a27164d37251598', 'data/docs/assets/snapshot-2026-11-18/data/core/daily.csv': 'a4392d1c9eafbc34272417f3158cc416f63ba9a9feabfc239cec0da9f06967f1', 'data/docs/assets/snapshot-2026-11-18/data/core/monthly.csv': 'c63661dd59b849239037e42678ac618261f8bd81a159f025c50c3c3b714c8f42', 'data/docs/assets/snapshot-2026-11-18/data/core/source_anchor.json': '2009e1e5b4c9739e5f255f19d135daeae13f736316186a46eaf4d647cba8e44e', 'data/docs/assets/snapshot-2026-11-18/data/core/summary.csv': 'dff5823cd8ea341024688ee2941280e9a15b50ea2eebc75e351f834b7364d92c', 'data/docs/assets/snapshot-2026-11-18/data/core/weekly.csv': '51d20632c07078b224be4ad5b626575c7627b5b8636e8edfe682393fbe96f45d', 'data/docs/assets/snapshot-2026-11-18/data/docs/fees.md': '5c2a9d8734bd439bc2f3d7d3bbf13393458368ec3a0818325da408f397197930', 'data/docs/assets/snapshot-2026-11-18/data/risk/stress.csv': '336bed3185b4bd8e5b8b3c5211fd6b7ff447c22e4463df57777385cd290004ea', 'data/docs/assets/snapshot-2026-11-18/data/risk/stress.md': '5c684735bd7691f8b273e94677aaa6ba634e6dd5856763d064f80e0db51ab473', 'data/docs/assets/snapshot-2026-11-18/data/risk/stress_daily.csv': '51c929154595b88caedbdd8f1e4feb948132e5a963e794d6c474e752904c6d9b', 'data/docs/assets/snapshot-2026-11-18/proof/core/cost-model.json': '07c0c2d644296c88d25509658928c7ebd1d1547ebfa3bca1ea2a8dd0fe9bd581', 'data/docs/assets/snapshot-2026-11-18/scripts/cost_view.py': '8f7d4ed6d582b34870e9b2799317cbbc8db4913881257a29c72313e116b2c93b', 'data/docs/caiso-investor-overview.md': '5f0677ae9060ac2313796a89de02752c6d353fa8d138f70657bf6c30d2b25c04', 'data/docs/currentiq-caiso-investor-brief.pdf': '5108c3336dfb2a10746254b2b561d872f21099586c07ec7e7fabed6b31568117'}

def verify_investor_docs(root):
    for name, digest in investor_files().items():
        require((root/name).is_file() and sha(root/name)==digest, 'Investor document hash differs')

def allowed(name):
    import recovery_contract
    if name=='scripts/recovery_contract.py' or (
        name.startswith('proof/core/') and recovery_contract.day_from_path(name.removeprefix('proof/core/'))
    ):
        return True
    return name in investor_files() or name in {'proof/core/historical/2026-11-17.json','proof/core/historical/2026-12-01.json','data/docs/fees.md','proof/dst-replay-2026-11.json','scripts/dst_replay_view.py','scripts/dst_older_view.py','proof/dst-replay-2024-to-2026.json'} or name in {'data/risk/stress.csv','data/risk/stress_daily.csv','data/risk/stress.md','data/risk/source_anchor.json','data/risk/publication.json','scripts/verify_risk.py','scripts/risk_view.py','scripts/risk_legacy_verify.py','proof/risk/fee-evidence.json'} or name in {'README.md','.gitignore','.gitattributes','.github/workflows/verify.yml','scripts/records.py','scripts/verify.py','scripts/verify_core.py','scripts/fill_ranges.py','scripts/priced_records.py','scripts/cost_view.py','scripts/version_router.py','scripts/history_projection10.py','proof/records.sha256','proof/tsa/freetsa_cacert.pem','proof/tsa/freetsa_tsa.crt','proof/core/programme.json','proof/core/history.json','proof/core/identity.json','proof/core/strict-awards.json','proof/core/ranges.json','proof/core/report-detail.json','proof/core/cost-model.json','proof/core/history10-aggregate.json','proof/core/sizing-amendment.json','proof/core/retrospective10.json','proof/network/programme.json','proof/network/history.json'} or name in {'data/core/'+n for n in ['daily.csv','weekly.csv','monthly.csv','summary.csv','metrics_bounds.csv','source_anchor.json','publication.json']} or bool(re.fullmatch(r'proof/(?:core|network)/(commitments|settlements)/\d{4}-\d{2}-\d{2}\.json',name)) or bool(re.fullmatch(r'proof/core/historical/(?:2026-10-(?:2[2-9]|3[01])|2026-11-(?:0[1-9]|1[0-5]))\.json',name))

def verify_scope(root,require_current=False,current=None):
    import verify_core
    root=Path(root);files={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and '.git' not in p.parts and '__pycache__' not in p.parts}
    require(all(allowed(n) for n in files),'Unexpected strategy/file in NETWORK publication')
    manifest={}
    for line in (root/'proof/records.sha256').read_text().splitlines():
        digest,name=line.split('  ',1);require(name not in manifest and allowed(name),'Unexpected/duplicate manifest entry');manifest[name]=digest
    require(set(manifest)==files-{'proof/records.sha256'},'NETWORK manifest inventory differs')
    for name,digest in manifest.items():require(sha(root/name)==digest,'NETWORK published file hash differs')
    for name,digest in {'freetsa_cacert.pem':'2151b61137ffa86bf664691ba67e7da0b19f98c758e3d228d5d8ebf27e044438','freetsa_tsa.crt':'8bfb0305bb64e2571ca507552ef3245cb1c2fee8728e0ff8689225081ea13467'}.items():require(sha(root/'proof/tsa'/name)==digest,'NETWORK timestamp trust anchor differs')
    identity=json.loads((root/'proof/core/identity.json').read_text())
    require(sha(root/'proof/core/identity.json')==IDENTITY_SHA,'CORE alias identity changed')
    require(identity['display_name']=='CORE' and identity['signed_strategy']=='NETWORK','CORE alias changed')
    require(sha(root/'proof/core/programme.json')==identity['source_programme_sha256'],'Frozen signed programme changed')
    legacy={p.relative_to(root).as_posix():sha(p) for p in (root/'proof/network').rglob('*') if p.is_file()}
    require(legacy==identity['legacy_proofs'],'Archived proof links changed')
    verify_investor_docs(root)
    import verify_risk
    verify_risk.verify_risk(root)
    import dst_replay_view
    dst_replay_view.verify(root)
    import dst_older_view
    dst_older_view.verify(root)
    return verify_core.verify(root,require_current,current)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',default=str(Path(__file__).resolve().parents[1]));p.add_argument('--require-current',action='store_true');a=p.parse_args();print(json.dumps(verify_scope(a.root,a.require_current)))
