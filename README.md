# JobLens · Fake Job Detector

JobLens is a local LLM-powered RAG application for screening job advertisements against the supplied labeled dataset. The supported application is a FastAPI backend with a React/Vite frontend. Ollama provides embeddings and grounded explanation selection; ChromaDB stores the persistent vector index; SQLite stores users, sessions, analyses, and reports.

## Run locally

Start Ollama once. If it is already running, do not start a second server:

```powershell
$env:OLLAMA_MODELS = 'D:\softwares\OllamaModels'
ollama pull all-minilm
ollama pull llama3.2:1b
ollama serve
```

From the project root, create the Python environment and start the backend:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

In a third terminal, start the frontend:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open http://127.0.0.1:5173. Backend health is available at http://127.0.0.1:8000/api/health and API documentation at http://127.0.0.1:8000/docs.

## Indexing

The production index is complete when all 17,880 dataset records are present and health reports `index_ready=true`. To build or resume it:

```powershell
.\.venv\Scripts\python.exe -m backend.build_db --batch-size 64 --workers 4
```

Use `--rebuild` only after intentionally changing the dataset or embedding model. The indexer validates the dataset fingerprint, model identity, record count, and completion metadata before analysis becomes available.

Provision an administrator from the project root with `python -m backend.manage_admin --email you@example.com` using the project environment.

## Configuration

Copy `.env.example` to `.env` when overrides are needed:

- `JOB_DETECTOR_DATA_DIR`: SQLite and Chroma storage directory.
- `JOB_DETECTOR_DATASET_PATH`: alternate CSV dataset path.
- `OLLAMA_HOST`: defaults to `http://127.0.0.1:11434`.
- `LLM_MODEL`: defaults to `llama3.2:1b`.
- `EMBED_MODEL`: defaults to `all-minilm`.
- `FRONTEND_ORIGIN`: allowed frontend origin for the API.

The default analysis flow retrieves up to five nearest records across both labels, calculates a transparent label-ratio risk indicator, and asks the local LLM only to select bounded evidence candidates. Every displayed quote is verified against stored source text. The score is not a calibrated probability of fraud.

## Tests

Backend and domain tests:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Frontend unit tests and production build:

```powershell
cd frontend
npm.cmd test
npm.cmd run build
npm.cmd run test:e2e
```

## Project structure

```text
backend/app/         FastAPI app, API routes, and schemas
backend/tests/       API and domain tests
backend/detector/    Auth, storage, dataset, RAG, explanations, reports, and risk logic
frontend/             React/Vite app, styles, tests, and browser checks
data/                SQLite database and persistent ChromaDB index
backend/build_db.py  Resumable production corpus indexer
backend/manage_admin.py  Trusted local administrator provisioning
backend/datasets/fake_job_postings.csv  Supplied labeled dataset
```

Keep the dataset, `data/`, Ollama model storage, and `.env` private in deployments beyond localhost.
