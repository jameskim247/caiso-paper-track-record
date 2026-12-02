"""Project verified retrospective results to the 10 MW price-taking scenario.

Prospective results never pass through this module. Original receipts remain
unchanged and each projected record binds the original receipt hash.
"""
import math


KEYS = (
    'submitted_mwh', 'submitted_segments', 'cleared_mwh_low', 'cleared_mwh_high',
    'gross_low', 'gross_high', 'base_cash_low', 'base_cash_high',
    'stress_cash_low', 'stress_cash_high', 'unknown_leg_hours',
)


def require(value, message):
    if not value:
        raise ValueError(message)


def projected_cash(original, field):
    value = float(original[field])
    if field in ('submitted_segments', 'unknown_leg_hours'):
        return value
    fixed = 18000/365 + .005*float(original['submitted_segments'])
    return 2*value + (fixed if '_cash_' in field else 0)


def verify_day(original, parent_proof, projected):
    """Validate an independently audited projection against a 5 MW receipt."""
    require(parent_proof['verified'] is True and
            parent_proof['precutoff_proof'] is False and
            parent_proof['funded_trades'] is False, 'Parent reconstruction is unverified')
    require(projected['original_evidence'] == original['evidence'] == parent_proof['evidence'] and
            projected['original_settlement_proof_id'] == original['settlement_proof_id'] ==
            parent_proof['independent_receipt_sha256'], 'Parent receipt binding differs')
    old = parent_proof['cash']
    bounds = projected['projected_bounds']
    require(set(KEYS).issubset(bounds) and set(KEYS).issubset(old),
            'Reconstruction cash fields are incomplete')
    for field in KEYS:
        require(math.isfinite(float(old[field])) and math.isfinite(float(bounds[field])) and
                abs(float(bounds[field])-projected_cash(old, field)) < 2e-6 and
                abs(float(original[field])-float(old[field])) < 1e-7,
                'Historical projection differs from reconciled parent')
    strict = projected['strict']
    require(set(strict) == {'gross','cleared','base','stress'}, 'Strict scenario fields differ')
    for name, stem in (('gross','gross'),('cleared','cleared_mwh'),
                       ('base','base_cash'),('stress','stress_cash')):
        require(math.isfinite(float(strict[name])) and
                float(bounds[stem+'_low'])-1e-7 <= float(strict[name]) <= float(bounds[stem+'_high'])+1e-7,
                'Strict scenario is outside independent cash bounds')
    require(float(strict['cleared']) == float(bounds['cleared_mwh_low']),
            'Strict scenario does not use minimum awards')
    return {**original, **bounds, 'selected_prices_complete':True}


def project(recovered, proofs, artifact, parent_programme_sha256, audit_sha256):
    require(artifact['schema']=='retrospective-hypothetical-sizing-v1' and
            artifact['multiplier']==2 and
            artifact['parent_programme_sha256']==parent_programme_sha256 and
            artifact['audit_sha256']==audit_sha256, 'Projection provenance differs')
    ready = [row for row in recovered if row.get('selected_prices_complete')]
    require(set(artifact['days']) == {row['op_day'] for row in ready},
            'Projection day inventory differs from parent receipts')
    result = []
    for original in recovered:
        if not original.get('selected_prices_complete'):
            result.append(original)
            continue
        day=original['op_day']
        result.append(verify_day(original, proofs['historical/'+day+'.json'],
                                 artifact['days'][day]))
    return result
