import json
import pytest

MATCHES = [{'id':'12','text':'Title: Assistant. We require an upfront fee before employment.', 'title':'Assistant','fraudulent':1}]
JOB = 'We require an upfront fee before employment. Apply for assistant work.'

class LLM:
    def __init__(self, data): self.data = data
    def chat(self, **kwargs):
        if isinstance(self.data, Exception): raise self.data
        return {'message':{'content':json.dumps(self.data)}}

def test_model_selects_verified_evidence_without_retyping_quotes():
    from backend.detector.explanation import explain, evidence_candidates
    candidates = evidence_candidates(JOB, MATCHES)
    result = explain(JOB, MATCHES, client=LLM({'selections': [0]}))
    assert result['status'] == 'generated'
    assert result['reasons'] == [candidates[0]]
    assert candidates[0]['job_quote'] in result['text']

def test_evidence_preserves_negation_in_source_sentences():
    from backend.detector.explanation import evidence_candidates
    job = 'We never require an upfront fee before employment.'
    records = [dict(MATCHES[0], text='All applicants must pay an upfront fee before employment.')]
    candidates = evidence_candidates(job, records)
    assert candidates
    assert all('never' in c['job_quote'] for c in candidates)
    assert all('must pay' in c['record_quote'] for c in candidates)

@pytest.mark.parametrize('newline', ['\n', '\r\n'])
def test_wrapped_sentences_preserve_negation_in_both_sources(newline):
    from backend.detector.explanation import evidence_candidates
    job = f'We never require{newline}an upfront fee before employment.'
    records = [dict(MATCHES[0], text=f'All applicants must pay{newline}an upfront fee before employment.')]
    candidates = evidence_candidates(job,records)
    assert candidates
    assert all('never require' in c['job_quote'] for c in candidates)
    assert all('must pay' in c['record_quote'] for c in candidates)

def test_evidence_never_hides_negation_after_input_window():
    from backend.detector.explanation import evidence_candidates
    prefix = 'x ' * 2485 + '. '
    job = prefix + 'An upfront fee before employment is never required.'
    candidates = evidence_candidates(job, MATCHES)
    assert candidates
    assert all('never required' in c['job_quote'] for c in candidates)

@pytest.mark.parametrize('selections', [[999], [-1], [True], ['0'], [0,0], [0,1,2,3], None])
def test_invalid_evidence_selections_are_not_presented(selections):
    from backend.detector.explanation import explain
    result = explain(JOB, MATCHES, client=LLM({'selections': selections}))
    assert result['status'] == 'fallback'
    assert result['reasons'] == []

def test_grounded_explanation_and_citations():
    from backend.detector.explanation import explain
    result = explain(JOB, MATCHES, 'English', client=LLM({'selections':[0]}))
    assert result['status'] == 'generated'
    assert len(result['reasons']) == 1
    assert result['reasons'][0]['record_id'] == '12'
    assert 'upfront fee' in result['text']

@pytest.mark.parametrize('data', [RuntimeError('offline'), {'reasons':[{'record_id':'99','job_quote':'upfront fee','record_quote':'upfront fee','reason':'invented'}]},
    {'reasons':[{'record_id':'12','job_quote':'guaranteed millions','record_quote':'upfront fee','reason':'invented'}]}])
def test_unavailable_or_ungrounded_model_returns_explicit_fallback(data):
    from backend.detector.explanation import explain
    result = explain(JOB, MATCHES, 'English', client=LLM(data))
    assert result['status'] == 'fallback'
    assert '1 of 1' in result['text']
    assert 'invented' not in result['text']

def test_no_evidence_and_language():
    from backend.detector.explanation import explain
    assert explain(JOB, [], 'English', client=LLM(RuntimeError()))['status'] == 'no_evidence'
    assert 'සාක්ෂි' in explain(JOB, [], 'සිංහල', client=LLM(RuntimeError()))['text']
    with pytest.raises(ValueError): explain(JOB, MATCHES, 'French', client=LLM({}))

def test_unrelated_quotes_and_intentionally_empty_are_not_explanations():
    from backend.detector.explanation import explain
    unrelated = {'reasons':[{'record_id':'12','job_quote':'assistant work','record_quote':'upfront fee'}]}
    assert explain(JOB,MATCHES,client=LLM(unrelated))['status'] == 'fallback'
    result = explain(JOB,MATCHES,client=LLM({'selections':[]}))
    assert result['status'] == 'no_shared_detail'
    assert 'No specific shared detail' in result['text']

def test_selected_quotes_are_canonical_source_text():
    from backend.detector.explanation import explain
    result = explain(JOB,MATCHES,client=LLM({'selections':[0]}))
    assert result['status'] == 'generated'
    assert result['reasons'][0]['job_quote'] in JOB
    assert result['reasons'][0]['record_quote'] in MATCHES[0]['text']

def test_explanation_context_is_bounded_for_local_one_billion_model():
    from backend.detector.explanation import explain
    class BoundedLLM(LLM):
        def chat(self,**kwargs):
            assert sum(len(m['content']) for m in kwargs['messages']) <= 6500
            return super().chat(**kwargs)
    job = JOB + ' ' + 'Office responsibilities and employment requirements. '*300
    matches = [dict(MATCHES[0],id=str(i),text=MATCHES[0]['text']+' '+('Office responsibilities and employment requirements. '*300)) for i in range(5)]
    result = explain(job,matches,client=BoundedLLM({'selections':[0]}))
    assert result['status'] == 'generated'
