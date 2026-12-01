import pytest

@pytest.mark.parametrize('labels,score,result', [([0,0,1,1,1],60,'High risk'),([0,1],50,'High risk'),([0,0,1],100/3,'Low risk'),([0],0,'Low risk'),([1],100,'High risk'),([],None,'Insufficient evidence')])
def test_exact_risk_formula(labels, score, result):
    from backend.detector.risk import score_matches
    risk = score_matches([{'fraudulent':label} for label in labels])
    if score is None: assert risk['score'] is None
    else: assert risk['score'] == pytest.approx(score)
    assert risk['result'] == result
    assert risk['total'] == len(labels)
    assert risk['fraudulent'] == sum(labels)

def test_invalid_evidence_rejected():
    from backend.detector.risk import score_matches
    with pytest.raises(ValueError): score_matches([{'fraudulent':2}])
    with pytest.raises(ValueError): score_matches([{'fraudulent':0}]*6)
