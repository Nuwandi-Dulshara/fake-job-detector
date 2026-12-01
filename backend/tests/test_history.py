import pytest

def setup_users(tmp_path):
    from backend.detector.auth import Auth
    from backend.detector.analysis import AnalysisService
    auth = Auth(tmp_path / 'app.sqlite3')
    tokens = []
    for email in ['alice@example.com','bob@example.com']:
        auth.register(email, 'a secure long password')
        tokens.append(auth.login(email, 'a secure long password'))
    return auth, AnalysisService(auth), tokens

class Retrieval:
    def retrieve(self, text):
        return [{'id':str(i),'text':'We need an assistant for office work.', 'title':'Assistant',
                 'fraudulent':int(i<3),'distance':0.1} for i in range(5)]

class Offline:
    def chat(self, **kwargs): raise ConnectionError('offline')

@pytest.mark.parametrize('change', ['job', 'language'])
def test_request_id_cannot_return_report_for_different_input(tmp_path, change):
    _, service, (alice, _) = setup_users(tmp_path)
    job = 'We need an assistant for office work. Apply with your experience.'
    service.analyze(alice, job, 'English', 'same-id', retriever=Retrieval(), llm=Offline())
    with pytest.raises(ValueError, match='request identifier'):
        service.analyze(alice, job + ' Different company.' if change == 'job' else job,
                        'English' if change == 'job' else 'සිංහල', 'same-id',
                        retriever=Retrieval(), llm=Offline())
    assert service.stats(alice)['total'] == 1

def test_analysis_saved_once_and_user_isolation(tmp_path):
    auth, service, (alice,bob) = setup_users(tmp_path)
    job = 'We need an assistant for office work. Please send your application.'
    id_ = service.analyze(alice, job, 'English', 'request-1', retriever=Retrieval(), llm=Offline())
    repeated = service.analyze(alice, job, 'English', 'request-1', retriever=Retrieval(), llm=Offline())
    assert repeated == id_
    row = service.get(alice,id_)
    assert row['score'] == 60 and row['result'] == 'High risk'
    assert row['job_text'] == job and row['created_at'] and row['explanation']
    assert len(row['matches']) == 5 and row['explanation_status'] == 'fallback'
    assert service.stats(alice) == {'total':1,'high':1,'low':0,'insufficient':0}
    assert service.stats(bob)['total'] == 0
    assert service.history(bob) == []
    with pytest.raises(PermissionError): service.get(bob,id_)
    auth.logout(alice)
    with pytest.raises(PermissionError): service.history(alice)

def test_empty_retrieval_is_not_low_risk(tmp_path):
    _, service, (alice,_) = setup_users(tmp_path)
    class Empty:
        def retrieve(self, text): return []
    id_ = service.analyze(alice, 'A sufficiently detailed job advertisement for an office assistant.',
                          'English','empty', retriever=Empty(),llm=Offline())
    assert service.get(alice,id_)['score'] is None
    assert service.stats(alice) == {'total':1,'high':0,'low':0,'insufficient':1}

def test_failed_retrieval_not_saved(tmp_path):
    _, service, (alice,_) = setup_users(tmp_path)
    class Broken:
        def retrieve(self, text): raise RuntimeError('index unavailable')
    with pytest.raises(RuntimeError):
        service.analyze(alice, 'A sufficiently detailed job advertisement for an office assistant.',
                        'English','broken', retriever=Broken())
    assert service.stats(alice)['total'] == 0

def test_retry_explanation_keeps_score_and_count(tmp_path):
    from test_explanation import LLM
    _, service, (alice,bob) = setup_users(tmp_path)
    id_ = service.analyze(alice,'We need an assistant for office work. Apply with your experience.',
                          'English','retry',retriever=Retrieval(),llm=Offline())
    llm = LLM({'selections':[0]})
    service.retry_explanation(alice,id_,llm=llm)
    row = service.get(alice,id_)
    assert row['score'] == 60 and row['explanation_status'] == 'generated'
    assert service.stats(alice)['total'] == 1
    with pytest.raises(PermissionError): service.retry_explanation(bob,id_,llm=llm)

def test_overlapping_failed_retry_cannot_replace_success(tmp_path):
    from test_explanation import LLM
    _, service, (alice, _) = setup_users(tmp_path)
    id_ = service.analyze(alice,'We need an assistant for office work. Apply with your experience.',
                          'English','overlap',retriever=Retrieval(),llm=Offline())
    class Overlap:
        def chat(self, **kwargs):
            service.retry_explanation(alice,id_,llm=LLM({'selections':[0]}))
            raise ConnectionError('late failed request')
    service.retry_explanation(alice,id_,llm=Overlap())
    assert service.get(alice,id_)['explanation_status'] == 'generated'
