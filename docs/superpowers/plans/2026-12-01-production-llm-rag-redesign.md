# Production LLM/RAG repair and UI redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Complete the real ChromaDB index, harden the local Ollama/RAG pipeline, finish backend/API integration, and ship a polished responsive React experience verified end-to-end.

**Architecture:** Preserve the current FastAPI + SQLite + ChromaDB + Ollama domain architecture. Add explicit readiness/model diagnostics at the backend boundary, keep analysis grounded in verified retrieved records, and improve the existing React application in place rather than adding a parallel UI.

**Tech Stack:** Python 3.11/3.12, pytest, FastAPI, SQLite, ChromaDB, Ollama, React, Vite, Vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-01-production-llm-rag-redesign-design.md`

## Global Constraints

- No dummy records, fabricated model responses, fake progress, or hard-coded “ready” flags.
- Ollama remains local and configurable through `OLLAMA_HOST`, `LLM_MODEL`, and `EMBED_MODEL`.
- Indexing is resumable and only marks the collection complete after count and metadata validation.
- The frontend accesses persistence only through FastAPI.
- Reports use persisted analysis data and verified evidence.

## Review Focus

- Missing/incompatible Ollama models must produce actionable degraded health, not a false-ready state; cover in backend health tests.
- Partial or stale Chroma collections must remain unavailable; cover in readiness/index tests.
- Duplicate request IDs and expired sessions must not create or expose analyses; cover in analysis/auth tests.
- Malformed or unsupported LLM evidence must fall back without changing the score; cover in explanation tests.
- Mobile layout and loading/error states must remain usable; cover in frontend tests and Playwright.

### Task 1: Establish failing integration coverage

**Files:** Modify `backend/tests/test_api_health.py`, `backend/tests/test_api_auth.py`, `tests/test_rag.py`, `tests/test_explanation.py`, `frontend/src/app.test.jsx`.

- [ ] Add tests for model-aware health, incomplete-index blocking, and analysis response persistence.
- [ ] Add frontend assertions for risk visualization, loading/error copy, and responsive navigation.
- [ ] Run focused tests and confirm they fail for the missing behavior.

### Task 2: Repair readiness and Ollama contracts

**Files:** Modify `detector/rag.py`, `backend/app/dependencies.py`, `backend/app/api/health.py`, `backend/app/schemas.py`, `backend/app/api/analyses.py`.

- [ ] Implement explicit index metadata/count validation and model availability diagnostics without bypassing readiness.
- [ ] Ensure embedding and chat failures map to clear API errors while preserving grounded fallback behavior.
- [ ] Run Python focused tests and the backend API suite.

### Task 3: Harden analysis, reports, and persistence edges

**Files:** Modify `detector/analysis.py`, `detector/reports.py`, `backend/app/api/analyses.py`, `backend/app/api/auth.py`; add only targeted tests where needed.

- [ ] Verify authenticated analysis, retries, duplicate request IDs, history/detail, and report generation use persisted real data.
- [ ] Normalize response fields and error handling so the frontend never has to infer backend state.
- [ ] Run all Python tests.

### Task 4: Redesign the React application in place

**Files:** Modify `frontend/src/main.jsx`, `frontend/src/styles.css`, `frontend/src/app.test.jsx`, `frontend/e2e/auth-navigation.spec.js`.

- [ ] Refine app shell, auth screens, dashboard cards, check form, result/risk visualization, evidence cards, history/detail, admin, and empty/error/loading states.
- [ ] Keep API calls real and preserve existing routes/features; do not add simulated analysis.
- [ ] Run Vitest and the Vite production build.

### Task 5: Run the real index and live verification

**Files:** Modify `README.md` only if verified commands/configuration need correction.

- [ ] Confirm Ollama is reachable and both configured models are installed.
- [ ] Run `build_db.py --batch-size 64 --workers 1` to resume/complete the actual dataset index.
- [ ] Verify collection count, expected count, metadata, and `/api/health`.
- [ ] Start backend/frontend, run Playwright, then execute a real register/login/analyze/history/report flow.
- [ ] Run the complete Python and frontend test suites and report any dependency-limited checks explicitly.

## Execution Order

Tasks 1–3 are backend/data prerequisites; Task 4 depends on their response contracts; Task 5 is the final real-service verification gate.
