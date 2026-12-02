import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get('JOB_DETECTOR_DATA_DIR', ROOT / 'data')).resolve()
DB_PATH = DATA_DIR / 'app.sqlite3'
CHROMA_PATH = DATA_DIR / 'chroma'
DATASET_PATH = Path(os.environ.get('JOB_DETECTOR_DATASET_PATH', ROOT / 'backend' / 'datasets' / 'fake_job_postings.csv')).resolve()
OLLAMA_HOST = os.environ.get('OLLAMA_HOST', 'http://127.0.0.1:11434')
LLM_MODEL = os.environ.get('LLM_MODEL', 'llama3.2:1b')
EMBED_MODEL = os.environ.get('EMBED_MODEL', 'all-minilm')
COLLECTION = 'job_advertisements_v1'
MAX_JOB_LENGTH = 20000
