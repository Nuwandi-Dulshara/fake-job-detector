"""A neighbor-label indicator, never a calibrated fraud probability."""

DISCLAIMER = ('This is a similarity-based risk indicator, not a verified probability of fraud. '
              'A low score does not establish that a job is legitimate. Verify the employer independently.')

def score_matches(matches):
    if len(matches) > 5 or any(m.get('fraudulent') not in (0,1) for m in matches):
        raise ValueError('Risk requires up to five records with valid binary fraud labels.')
    total = len(matches)
    fraudulent = sum(m['fraudulent'] for m in matches)
    score = fraudulent / total * 100 if total else None
    result = 'Insufficient evidence' if score is None else ('High risk' if score >= 50 else 'Low risk')
    return {'score':score, 'result':result, 'total':total, 'fraudulent':fraudulent}
