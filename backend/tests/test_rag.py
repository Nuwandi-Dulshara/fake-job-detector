import csv
import pytest

def write_csv(path, rows):
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['job_id','title','description','company_profile','fraudulent'])
        writer.writeheader()
        writer.writerows(rows)

def test_clean_dataset_missing_and_labels(tmp_path):
    from backend.detector.dataset import load_jobs
    p = tmp_path / 'jobs.csv'
    write_csv(p, [{'job_id':1,'title':'Engineer','description':'<p>Build &amp; test</p>','fraudulent':0},
                  {'job_id':2,'title':'Assistant','fraudulent':1}])
    jobs = load_jobs(p)
    assert len(jobs) == 2
    assert jobs[0]['text'] == 'Title: Engineer\nDescription: Build & test'
    assert 'nan' not in jobs[1]['text']
    assert [j['fraudulent'] for j in jobs] == [0,1]
    write_csv(p, [{'job_id':1,'title':'Engineer','fraudulent':'maybe'}])
    with pytest.raises(ValueError, match='label'): load_jobs(p)

def test_duplicate_ids_rejected(tmp_path):
    from backend.detector.dataset import load_jobs
    p = tmp_path / 'jobs.csv'
    write_csv(p, [{'job_id':1,'title':'A','fraudulent':0}, {'job_id':1,'title':'B','fraudulent':1}])
    with pytest.raises(ValueError, match='unique'): load_jobs(p)

class Embedder:
    def embed(self, **kwargs):
        return {'embeddings': [[1.0,0.0] for _ in kwargs['input']]}

@pytest.mark.parametrize('corruption', ['missing_document', 'duplicate_id', 'nan_distance', 'blank_document'])
def test_corrupt_retrieval_never_produces_a_misleading_score(corruption):
    from backend.detector.rag import Retriever, ServiceUnavailable
    class CorruptCollection:
        def count(self): return 2
        def query(self, **kwargs):
            response = {'ids': [['1', '2']], 'documents': [['Office assistant work', 'Office manager work']],
                        'metadatas': [[{'fraudulent': 0}, {'fraudulent': 1}]], 'distances': [[0.1, 0.2]]}
            if corruption == 'missing_document': response['documents'][0].pop()
            if corruption == 'duplicate_id': response['ids'][0][1] = '1'
            if corruption == 'nan_distance': response['distances'][0][1] = float('nan')
            if corruption == 'blank_document': response['documents'][0][1] = ''
            return response
    with pytest.raises(ServiceUnavailable, match='index'):
        Retriever(collection=CorruptCollection(), client=Embedder()).retrieve(
            'We need an office assistant with relevant work experience.')

@pytest.mark.parametrize('value', [None, 123, []])
def test_non_text_job_is_a_validation_error(value):
    from backend.detector.rag import validate_job
    with pytest.raises(ValueError): validate_job(value)

def test_chroma_retrieves_both_classes_and_fewer_than_five(tmp_path):
    import chromadb
    from backend.detector.rag import Retriever, index_jobs
    from backend.detector.config import EMBED_MODEL
    collection = chromadb.PersistentClient(path=str(tmp_path / 'chroma')).create_collection(
        'jobs_test', metadata={'embedding_model':EMBED_MODEL,'hnsw:space':'cosine'})
    jobs = [{'id':str(i),'title':f'Job {i}','text':f'Job description {i}', 'fraudulent':i%2} for i in range(3)]
    index_jobs(collection, jobs, Embedder(), batch_size=2)
    assert collection.count() == 3
    index_jobs(collection, jobs, Embedder(), batch_size=2)
    assert collection.count() == 3
    retriever = Retriever(collection=collection, client=Embedder())
    matches = retriever.retrieve('This is a sufficiently long job advertisement for testing.')
    assert len(matches) == 3
    assert {m['fraudulent'] for m in matches} == {0,1}
    assert all(m['text'] and m['id'] for m in matches)

def test_empty_collection_and_input_validation(tmp_path):
    import chromadb
    from backend.detector.rag import Retriever
    c = chromadb.PersistentClient(path=str(tmp_path / 'chroma')).create_collection('empty_jobs')
    r = Retriever(collection=c, client=Embedder())
    assert r.retrieve('A valid job advertisement with enough detail for testing.') == []
    for text in ['', '   ', 'short', 'x'*20001]:
        with pytest.raises(ValueError): r.retrieve(text)

def test_invalid_build_options_do_not_change_existing_index(tmp_path):
    from backend.build_db import build
    from backend.detector.rag import chroma_client
    from backend.detector.config import COLLECTION
    p = tmp_path / 'jobs.csv'
    write_csv(p,[{'job_id':1,'title':'Engineer','description':'Build things','fraudulent':0}])
    client = chroma_client(tmp_path/'chroma')
    collection = client.create_collection(COLLECTION)
    collection.add(ids=['keep'],embeddings=[[1.0,0.0]],documents=['preserve this'])
    with pytest.raises(ValueError): build(p,tmp_path/'chroma',batch_size=0,rebuild=True)
    assert client.get_collection(COLLECTION).count() == 1

def test_chroma_count_failure_is_actionable():
    from backend.detector.rag import Retriever,ServiceUnavailable
    class Broken:
        def count(self): raise RuntimeError('disk failure')
    with pytest.raises(ServiceUnavailable,match='index'):
        Retriever(collection=Broken(),client=Embedder()).retrieve('A sufficiently long job advertisement for testing.')

def test_only_five_nearest_records_determine_risk(tmp_path):
    import chromadb
    from backend.detector.rag import Retriever
    from backend.detector.risk import score_matches
    c = chromadb.PersistentClient(path=str(tmp_path/'chroma')).create_collection('nearest_jobs',metadata={'hnsw:space':'cosine'})
    c.add(ids=[str(i) for i in range(7)], embeddings=[[1.0,i/10] for i in range(7)],
          documents=[f'Example job {i}' for i in range(7)],
          metadatas=[{'fraudulent':int(i>=3),'title':f'Job {i}'} for i in range(7)])
    matches = Retriever(collection=c,client=Embedder()).retrieve('A sufficiently long advertisement for an office job.')
    assert [m['id'] for m in matches] == ['0','1','2','3','4']
    assert score_matches(matches)['score'] == 40

def test_interrupted_build_resumes_and_rejects_changed_dataset(tmp_path, monkeypatch):
    from backend import build_db
    from backend.detector.config import COLLECTION
    from backend.detector.rag import chroma_client, ServiceUnavailable
    p = tmp_path / 'jobs.csv'
    rows = [{'job_id': i, 'title': 'Assistant', 'description': 'Office work', 'fraudulent': i % 2}
            for i in range(3)]
    write_csv(p, rows)
    class Interrupted(Embedder):
        calls = 0
        def embed(self, **kwargs):
            self.calls += 1
            if self.calls == 2: raise ConnectionError('interrupted')
            return super().embed(**kwargs)
    monkeypatch.setattr(build_db, 'ollama_client', Interrupted)
    with pytest.raises(ServiceUnavailable): build_db.build(p, tmp_path/'chroma', batch_size=1)
    c = chroma_client(tmp_path/'chroma').get_collection(COLLECTION)
    assert c.count() == 1 and not c.metadata['complete']
    monkeypatch.setattr(build_db, 'ollama_client', Embedder)
    assert build_db.build(p, tmp_path/'chroma', batch_size=1) == 3
    c = chroma_client(tmp_path/'chroma').get_collection(COLLECTION)
    assert c.metadata['complete']
    assert build_db.build(p, tmp_path/'chroma') == 3
    rows[0]['description'] = 'Changed advertisement'
    write_csv(p, rows)
    with pytest.raises(ValueError, match='changed'): build_db.build(p, tmp_path/'chroma')
    assert c.count() == 3

def test_production_retriever_rejects_incompatible_embedding_length(tmp_path, monkeypatch):
    import backend.detector.rag as rag
    from backend.detector.config import COLLECTION, EMBED_MODEL
    c = rag.chroma_client(tmp_path/'chroma')
    c.create_collection(COLLECTION, metadata={'complete': True, 'expected_count': 0,
        'embedding_model': EMBED_MODEL, 'embedding_chars': 100})
    monkeypatch.setattr(rag, 'chroma_client', lambda: c)
    with pytest.raises(rag.ServiceUnavailable, match='index'):
        rag.Retriever(client=Embedder())
