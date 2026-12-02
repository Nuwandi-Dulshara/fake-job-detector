"""Ollama embeddings and cosine nearest-neighbor retrieval across both labels."""
import math
from concurrent.futures import ThreadPoolExecutor

import chromadb
import ollama
from chromadb.config import Settings

from backend.detector.config import CHROMA_PATH, COLLECTION, EMBED_MODEL, OLLAMA_HOST, MAX_JOB_LENGTH

EMBED_CHARS = 4000

class ServiceUnavailable(RuntimeError):
    pass

def ollama_client():
    return ollama.Client(host=OLLAMA_HOST, timeout=180)

def run_model(operation, **kwargs):
    """Retry a crashed local model runner once using the CPU."""
    try:
        return operation(**kwargs)
    except ollama.ResponseError as exc:
        if exc.status_code != 500 or 'process has terminated' not in str(exc):
            raise
        kwargs['options'] = {**kwargs.get('options', {}), 'num_gpu': 0}
        return operation(**kwargs)

def chroma_client(path=CHROMA_PATH):
    return chromadb.PersistentClient(path=str(path), settings=Settings(anonymized_telemetry=False))

def validate_job(text):
    if not isinstance(text, str):
        raise ValueError('Paste a job advertisement as text.')
    text = text.strip()
    if len(text) < 30 or len(text) > MAX_JOB_LENGTH:
        raise ValueError(f'Paste a job advertisement of 30–{MAX_JOB_LENGTH:,} characters.')
    return text

def embed(client, texts, query=False):
    prefix = 'search_query: ' if query else 'search_document: '
    try:
        inputs = [prefix + t[:EMBED_CHARS] for t in texts]
        response = run_model(client.embed, model=EMBED_MODEL, input=inputs, truncate=True)
        vectors = response['embeddings']
        if len(vectors) != len(texts) or any(not v or not all(math.isfinite(x) for x in v) for v in vectors):
            raise ValueError('Invalid embedding response')
        return vectors
    except Exception as exc:
        raise ServiceUnavailable(f'Embedding service unavailable for {EMBED_MODEL}. Start Ollama and run: ollama pull {EMBED_MODEL}') from exc

def index_jobs(collection, jobs, client, batch_size=16, progress=None, workers=1):
    if batch_size < 1:
        raise ValueError('Batch size must be positive.')
    if not isinstance(workers, int) or not 1 <= workers <= 8:
        raise ValueError('Workers must be between 1 and 8.')
    for start in range(0, len(jobs), batch_size):
        batch = jobs[start:start + batch_size]
        existing = set(collection.get(ids=[j['id'] for j in batch], include=[])['ids'])
        pending = [j for j in batch if j['id'] not in existing]
        if pending:
            chunks = [pending[start:start + max(1, (len(pending) + workers - 1) // workers)]
                      for start in range(0, len(pending), max(1, (len(pending) + workers - 1) // workers))]
            if workers == 1 or len(chunks) == 1:
                vector_chunks = [embed(client, [j['text'] for j in chunks[0]])]
            else:
                with ThreadPoolExecutor(max_workers=min(workers, len(chunks))) as pool:
                    vector_chunks = list(pool.map(lambda chunk: embed(client, [j['text'] for j in chunk]), chunks))
            vectors = [vector for chunk in vector_chunks for vector in chunk]
            collection.upsert(ids=[j['id'] for j in pending], embeddings=vectors,
                              documents=[j['text'] for j in pending],
                              metadatas=[{'fraudulent':j['fraudulent'], 'title':j['title']} for j in pending])
        if progress:
            progress(min(start + batch_size, len(jobs)), len(jobs))

class Retriever:
    def __init__(self, collection=None, client=None):
        self.client = client if client is not None else ollama_client()
        if collection is None:
            try:
                collection = chroma_client().get_collection(COLLECTION, embedding_function=None)
                meta = collection.metadata or {}
                if (not meta.get('complete') or meta.get('embedding_model') != EMBED_MODEL
                    or meta.get('embedding_chars') != EMBED_CHARS):
                    raise ValueError('Incomplete or incompatible index')
                if collection.count() != meta.get('expected_count'):
                    raise ValueError('Incomplete index')
            except Exception as exc:
                raise ServiceUnavailable('The job index is not ready. Run python -m backend.build_db first.') from exc
        self.collection = collection

    def retrieve(self, text):
        text = validate_job(text)
        try:
            count = self.collection.count()
            if count == 0:
                return []
            vectors = embed(self.client, [text], query=True)
            result = self.collection.query(query_embeddings=vectors, n_results=min(5, count),
                                           include=['documents','metadatas','distances'])
            fields = [result[key][0] for key in ('ids', 'documents', 'metadatas', 'distances')]
            if any(len(field) != len(fields[0]) for field in fields) or len(fields[0]) > min(5, count):
                raise ValueError('Inconsistent retrieval response')
            if len(set(fields[0])) != len(fields[0]):
                raise ValueError('Duplicate retrieved records')
            matches = []
            for id_, document, meta, distance in zip(*fields):
                if (not isinstance(id_, str) or not id_ or not isinstance(document, str)
                    or not document.strip() or not math.isfinite(float(distance))):
                    raise ValueError('Invalid retrieved evidence')
                if meta.get('fraudulent') not in (0,1):
                    raise ValueError('Invalid stored label')
                matches.append({'id':id_, 'text':document, 'title':meta.get('title','Untitled job'),
                                'fraudulent':int(meta['fraudulent']), 'distance':float(distance)})
            return matches
        except ServiceUnavailable:
            raise
        except Exception as exc:
            raise ServiceUnavailable('Unable to query the job index. Check or rebuild it with python -m backend.build_db.') from exc
