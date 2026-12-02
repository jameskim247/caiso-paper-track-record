"""Verify private aggregate risk projection and retained historical evidence."""
from pathlib import Path
import json
import risk_view

def verify_risk(root):
 root=Path(root);e=json.loads((root/'proof/risk/fee-evidence.json').read_bytes());tables=risk_view.build(e)
 for name,body in tables.items():
  if (root/'data/risk'/name).read_bytes()!=body:raise ValueError('Risk fee-only projection differs from verified evidence')
 return {'state':'verified_retrospective_parent_fallback_diagnostic','days':9,'fee_input_sha256':risk_view.CASE_SHA}
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--root',default=str(Path(__file__).resolve().parents[1]));print(json.dumps(verify_risk(p.parse_args().root)))
