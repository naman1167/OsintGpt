# Repository Audit

## Audit timestamp

2026-08-21T10:16:25+05:30

## Working directory

`/Users/namansethi/Desktop/Osint_Gpt`

## Candidate directories

| Directory | Classification | Evidence | Confidence |
|---|---|---|---|
| `/Users/namansethi/Desktop/Osint_Gpt` | `active_backend_project` (Legacy Root) | `pyproject.toml` (`fraudtrace-osint-agent`), `app/main.py`, `data/fraudtrace.db` (SQLite/SQLAlchemy), no frontend SPA | High |
| `/Users/namansethi/Desktop/Osint_Gpt/opentrace-local` | `full_stack_project` (Active OpenTrace) | `backend/pyproject.toml` (`opentrace-local`), FastAPI + Motor/MongoDB, `frontend/package.json` (`opentrace-local-frontend`), Vite + React + TS | High |

## Actual OpenTrace Local project

The directory `/Users/namansethi/Desktop/Osint_Gpt/opentrace-local` contains the actual active OpenTrace Local implementation. It includes both the active backend (`opentrace-local/backend`) powered by FastAPI and Motor/MongoDB, and the active frontend (`opentrace-local/frontend`) powered by Vite, React, and TypeScript.

## Frontend status

- **Is a frontend present?**: Yes (`frontend_confirmed`)
- **Exact frontend directory**: `/Users/namansethi/Desktop/Osint_Gpt/opentrace-local/frontend`
- **Framework**: React 18 + Vite 6 + TypeScript 5 + Tailwind CSS 3
- **Entry file**: `opentrace-local/frontend/src/main.tsx` and `opentrace-local/frontend/src/App.tsx`
- **Package manager**: `npm` (contains `package.json` and `package-lock.json`)
- **Available scripts**: `dev` (`vite`), `build` (`tsc && vite build`), `preview` (`vite preview`)
- **Is it a GPT-like chat interface already?**: No. It is currently structured as a multi-page dashboard UI (`DashboardPage.tsx`, `InvestigationDetailPage.tsx`, `ProvidersPage.tsx`).
- **Are there dashboard pages?**: Yes (`DashboardPage.tsx`, `InvestigationDetailPage.tsx`, `ProvidersPage.tsx`).
- **Frontend completeness**: Complete dashboard SPA implementation ready for expansion/refactoring.

## Backend status

- **Exact backend directory**: `/Users/namansethi/Desktop/Osint_Gpt/opentrace-local/backend`
- **Framework**: FastAPI 0.115 + Uvicorn + Pydantic v2 + Motor 3.6 (Async MongoDB)
- **Main entrypoint**: `opentrace-local/backend/app/main.py`
- **Existing API routes**: `/api/investigations`, `/api/indicators`, `/api/scans`, `/api/providers`, `/api/reports`, `/api/evidence`, `/api/challenges`
- **Existing provider/tool registry**: `app/providers/registry.py` (Wayback Machine, VirusTotal, URLScan.io) and `app/local_tools/registry.py` (ExifTool, Sherlock, Maigret)
- **Existing scan engine**: `app/orchestrator/scan_planner.py` & `executor.py` (3 scan modes: Offline evidence analysis, Local-tools scan, Approved external scan)
- **Existing database integration**: Motor async MongoDB driver (`app/db.py`)
- **Existing authentication**: None (Localhost binding security model)

## Existing OpenTrace features

- **Three Scan Modes**: `Offline evidence analysis`, `Local-tools scan`, `Approved external scan`.
- **Verified Adapters**: ExifTool, Sherlock, Maigret, Wayback Machine, VirusTotal, URLScan.io.
- **Human Verification Checkpoint & CAPTCHA Relay**: `app/security/challenge_detector.py`, `app/security/human_verification.py`, `app/security/simple_captcha_relay.py`, `app/api/challenges.py`. Single-use session cookie purging upon resolution.
- **Manual Approval Gate**: `ApprovalGateModal.tsx` for network-active external scans.
- **Evidence Graph Correlation**: `app/correlation/graph.py`, `EvidenceGraphView.tsx`.
- **Scam Evidence Pack Generator**: 13-step report generator (`app/export/scam_pack.py`, `ScamEvidencePackModal.tsx`).
- **Test Suite**: 29 passed unit tests in `app/tests/`.

## Duplicate or nested project analysis

- **Root project (`/Users/namansethi/Desktop/Osint_Gpt`)**: Represents the initial/legacy `fraudtrace-osint-agent` prototype using SQLite (`data/fraudtrace.db`), SQLAlchemy, and server-side templates without a React SPA frontend.
- **Nested project (`/Users/namansethi/Desktop/Osint_Gpt/opentrace-local`)**: Represents the active, decoupled full-stack architecture with `backend/` (FastAPI + Async MongoDB) and `frontend/` (Vite + React + Tailwind SPA).

## Existing tests and verification

- **Test locations**: `opentrace-local/backend/app/tests/` (`test_api_endpoints.py`, `test_challenge_verification.py`, `test_local_tools.py`, `test_normalizers.py`, `test_providers.py`, `test_security.py`)
- **Backend test command**: `PYTHONPATH=. pytest` (executed from `opentrace-local/backend`)
- **Frontend build command**: `npm run build` (executed from `opentrace-local/frontend`)
- **Lint/type-check commands**: `ruff check .`, `mypy app` (backend), `tsc --noEmit` (frontend)
- **Dependency installation**: Installed in `.venv` (Python 3.13) and `frontend/node_modules`.
- **Audit execution**: Tests were not re-run during this read-only audit.

## Files that must not be overwritten

- `opentrace-local/backend/app/main.py`
- `opentrace-local/backend/app/config.py`
- `opentrace-local/backend/app/db.py`
- `opentrace-local/backend/pyproject.toml`
- `opentrace-local/backend/app/providers/registry.py`
- `opentrace-local/backend/app/local_tools/registry.py`
- `opentrace-local/backend/app/security/challenge_detector.py`
- `opentrace-local/backend/app/security/human_verification.py`
- `opentrace-local/backend/app/tests/test_challenge_verification.py`
- `opentrace-local/frontend/package.json`
- `opentrace-local/frontend/src/App.tsx`
- `opentrace-local/docker-compose.yml`

## Recommended implementation root

`/Users/namansethi/Desktop/Osint_Gpt/opentrace-local`

## Recommended next command

```bash
cd /Users/namansethi/Desktop/Osint_Gpt/opentrace-local && ls -la
```

## Migration warnings

- **Dual-backend confusion**: Avoid running or editing root `app/main.py` (which targets SQLite `fraudtrace-osint-agent`). All active development belongs in `opentrace-local/backend/`.
- **Database driver mismatch**: Root uses SQLAlchemy/SQLite, while `opentrace-local` uses Motor/MongoDB.
- **Port conflicts**: Backend port 8000 and Frontend port 5173 should be verified when starting dev servers.
- **Frontend refactoring target**: The user prompt mandates a single GPT-like chat interface as the primary workspace, replacing the current multi-page dashboard routes.

## Final answer

```text
ACTIVE PROJECT: /Users/namansethi/Desktop/Osint_Gpt/opentrace-local
FRONTEND: frontend_confirmed
FRONTEND PATH: /Users/namansethi/Desktop/Osint_Gpt/opentrace-local/frontend
BACKEND PATH: /Users/namansethi/Desktop/Osint_Gpt/opentrace-local/backend
RECOMMENDED WORKING DIRECTORY: /Users/namansethi/Desktop/Osint_Gpt/opentrace-local
DO NOT EDIT YET: yes
```
