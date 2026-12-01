# JobLens production LLM/RAG repair and redesign

## Intent

Make JobLens a genuinely usable local LLM-powered fake-job screening application. A user must be able to register, authenticate, submit a job advertisement, receive a ChromaDB nearest-neighbor result grounded in the supplied labeled dataset, receive a validated Ollama explanation, review history, and generate/view reports without hidden setup failures. The interface should communicate evidence and uncertainty clearly while feeling polished, modern, and responsive.

## Goals

- Complete and validate the resumable production ChromaDB index for every dataset row.
- Make Ollama model availability, embedding compatibility, index readiness, and analysis errors observable and actionable.
- Preserve grounded RAG behavior: real embeddings, real retrieval, real stored labels, bounded source evidence, and verified LLM-selected quotes.
- Ensure registration, login, protected analysis, history, dashboard, admin, and report flows work through the FastAPI backend.
- Redesign the React UI with responsive navigation, clear information hierarchy, loading/skeleton states, risk visualization, evidence cards, accessible forms, and useful empty/error states.
- Add regression and integration coverage for the index readiness contract, API behavior, and core UI states.

## Non-goals and anti-goals

- No dummy records, fabricated model responses, fake progress, or hard-coded “ready” flags.
- No external hosted LLM or embedding service; Ollama remains local and configurable.
- No claim that the dataset ratio is a calibrated probability or a definitive fraud determination.
- No destructive database/index reset unless explicitly requested; indexing must resume safely.

## Constraints and calls

- Keep the existing Python domain modules, SQLite schema, FastAPI backend, React/Vite frontend, ChromaDB collection, and CSV dataset unless a targeted change is required by a failing test.
- Use the configured `LLM_MODEL` and `EMBED_MODEL`, with startup/health diagnostics that identify missing or incompatible models.
- Indexing remains resumable and single-worker by default for reliability; concurrency may be used only when it is safe for the installed Ollama service.
- The frontend must not bypass backend authentication or access SQLite/Chroma directly.
- Reports must use persisted analysis data and verified evidence, not re-generated client-side summaries.

## Approaches considered

1. Repair and extend the current architecture (chosen): lowest migration risk, preserves existing tests/data, and directly addresses the incomplete index and integration seams.
2. Replace the analysis flow with a new orchestration layer: cleaner long-term boundaries but unnecessary migration risk for this request.
3. Rebuild the UI and backend from scratch: rejected because it would discard working security, persistence, and evidence-validation behavior.

## Design

### Index and service readiness

The build command validates the CSV, computes a dataset fingerprint, resumes missing IDs, validates count/metadata, and only then marks the collection complete. Health reports index count/expected count, collection metadata, Ollama reachability, and configured model status. Analysis returns a clear service-unavailable response when readiness is false.

### Analysis pipeline

The backend validates input and session, embeds the submitted advertisement with the query prefix, retrieves up to five records across both labels, computes the transparent label-ratio indicator, asks Ollama only to select bounded candidate evidence, verifies every selected quote against persisted source text, stores the complete report, and serves that report to the frontend.

### UI

Use a restrained dark-ink/amber/cyan visual system with generous spacing, readable type scale, responsive sidebar/mobile navigation, status badges, a circular or segmented risk indicator, retrieval evidence cards, explanation status, and visible caveats. Loading states use skeletons/spinners tied to real requests. Errors distinguish authentication, validation, unavailable services, and unexpected failures.

### Verification

Run the Python test suite, frontend unit tests, frontend production build, and browser checks. With Ollama running, complete the real index and run the live health/auth/analysis/report flow. Any unavailable external dependency is reported explicitly rather than masked.

## Acceptance criteria

- The production collection contains every expected dataset ID and has compatible metadata with `complete=true`.
- `/api/health` accurately reports index and Ollama readiness.
- A real authenticated analysis returns retrieved records, score/classification, grounded explanation status, and persisted history.
- Frontend build/tests and backend tests pass, and the redesigned pages are responsive at desktop and mobile widths.
- No user-visible path relies on placeholder AI output or simulated retrieval.
