"""Validate and embed the complete CSV. Re-running resumes interrupted builds."""
import argparse
import time

from backend.detector.config import CHROMA_PATH, COLLECTION, DATASET_PATH, EMBED_MODEL
from backend.detector.dataset import dataset_digest, load_jobs
from backend.detector.rag import EMBED_CHARS, chroma_client, index_jobs, ollama_client

def build(dataset=DATASET_PATH, path=CHROMA_PATH, batch_size=16, rebuild=False, workers=1):
    if not isinstance(batch_size,int) or not 1 <= batch_size <= 256:
        raise ValueError('Batch size must be between 1 and 256.')
    jobs = load_jobs(dataset)
    fraudulent = sum(j['fraudulent'] for j in jobs)
    print(f'Validated {len(jobs):,} jobs: {len(jobs)-fraudulent:,} real, {fraudulent:,} fraudulent.', flush=True)
    fingerprint = dataset_digest(dataset)
    client = chroma_client(path)
    names = [c.name for c in client.list_collections()]
    if COLLECTION in names and rebuild:
        client.delete_collection(COLLECTION)
        names.remove(COLLECTION)
    metadata = {'embedding_model':EMBED_MODEL, 'dataset_sha256':fingerprint,
                'expected_count':len(jobs), 'complete':False, 'embedding_chars':EMBED_CHARS,
                'hnsw:space':'cosine'}
    if COLLECTION in names:
        collection = client.get_collection(COLLECTION, embedding_function=None)
        old = collection.metadata or {}
        if any(old.get(k) != metadata[k] for k in ['embedding_model','dataset_sha256','embedding_chars']):
            raise ValueError('Dataset or embedding configuration changed. Re-run with --rebuild.')
    else:
        collection = client.create_collection(COLLECTION, metadata=metadata, embedding_function=None)
    start = time.monotonic()
    def progress(done, total):
        if done % (batch_size * 10) == 0 or done == total:
            print(f'{done:,}/{total:,} indexed ({time.monotonic()-start:.0f}s)', flush=True)
    index_jobs(collection, jobs, ollama_client(), batch_size, progress, workers)
    if collection.count() != len(jobs):
        raise ValueError('Index count does not match the dataset.')
    # Metadata updates cannot change HNSW distance configuration.
    metadata.pop('hnsw:space')
    metadata['complete'] = True
    collection.modify(metadata=metadata)
    print(f'Index ready: {collection.count():,} records in {path}', flush=True)
    return collection.count()

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', default=str(DATASET_PATH))
    parser.add_argument('--batch-size', type=int, default=16)
    parser.add_argument('--rebuild', action='store_true', help='Replace this application’s existing job index.')
    parser.add_argument('--workers', type=int, default=1, help='Concurrent Ollama embedding requests (1-8).')
    args = parser.parse_args()
    try:
        build(args.dataset, batch_size=args.batch_size, rebuild=args.rebuild, workers=args.workers)
    except Exception as exc:
        parser.exit(1, f'Index build failed: {exc}\nRe-run the same command to resume an interrupted build.\n')
