# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**LifeDirector** is an AI-powered personal narrative engine. Users write journal entries (text or audio), and the system uses a local Ollama LLM to transform them into cinematic story chapters. Images can be generated via fal.ai (cloud SDXL). Audio is transcribed via a local Whisper service.

## Repository Layout

```
lifedirector/
  backend/          # FastAPI (Python 3.11+, async SQLAlchemy + SQLite)
  frontend/         # React 18 + Vite + TypeScript + Tailwind
  nginx/            # Reverse proxy config (prod only)
  scripts/          # Checkpoint validation shell scripts
  docker-compose.yml          # Dev: backend + frontend + ollama + whisper
  docker-compose.prod.yml     # Prod: adds nginx, removes volume mounts
  data/             # SQLite DB + uploaded images/audio (gitignored)
```

## Development Commands

### Running the stack
```bash
# Start everything (from lifedirector/)
docker compose up -d

# Verify all services are healthy
bash scripts/checkpoint_0.sh
```

### Backend (inside `backend/`)
```bash
# Install deps (editable)
pip install -e ".[dev]"

# Run tests
pytest

# Run a single test file
pytest tests/test_entries_api.py -v

# Run a single test
pytest tests/test_entries_api.py::test_create_entry_text -v

# Lint / format
ruff check src/
black src/
mypy src/

# Database migrations
alembic upgrade head
alembic revision --autogenerate -m "description"
```

### Frontend (inside `frontend/`)
```bash
pnpm install
pnpm dev           # Vite dev server on :5173
pnpm build         # TypeScript check + Vite build
pnpm lint          # ESLint (0 warnings allowed)
pnpm format        # Prettier
pnpm test          # Vitest unit tests
pnpm e2e           # Playwright e2e tests
```

## Architecture

### Backend service flow

1. `POST /entries` — accepts `multipart/form-data` with optional audio upload. Audio is saved to `$AUDIO_DIR/{user_id}/{uuid}.ext` then transcribed in a background task via Whisper.
2. After every entry, `debounce_manager.schedule(user_id)` cancels any pending narrative generation and reschedules it `NARRATIVE_DEBOUNCE_SECONDS` (default 300s) later — so rapid entries only produce one chapter.
3. `NarrativeService.generate_for_user()` fetches the last N entries (sliding window, token-capped), pulls the active prompt version from `PromptRegistry`, streams the Ollama response token-by-token to SSE (`narrative.token`), then persists a `NarrativeChapter`. On completion it fires `narrative.complete` SSE and enqueues background quality scoring.
4. `QualityScorer` grades each chapter and `DriftDetector` compares the current ISO week's average score against a 4-week rolling average; a >10% drop emits a `drift.alert` SSE event and surfaces via `GET /mlops/drift`.

### Key backend modules

| Path | Role |
|------|------|
| `src/lifedirector/config.py` | All config via `pydantic-settings`; read with `get_settings()` (cached) |
| `src/lifedirector/database.py` | Async SQLAlchemy engine + `get_db` FastAPI dependency |
| `src/lifedirector/services/narrative.py` | Core LLM pipeline + debounce manager |
| `src/lifedirector/services/prompt_registry.py` | Versioned system prompts stored in DB; seeds default on first run |
| `src/lifedirector/services/sse.py` | `sse_manager` — per-user SSE event bus consumed by `GET /events/{user_id}` |
| `src/lifedirector/routers/mlops.py` | Quality scores + drift report endpoints |

### Auth note

Auth is stubbed — `get_current_user_id()` in `routers/entries.py` always returns `1`. Real JWT auth is deferred to a later phase.

### Frontend

React 18 + Vite + TypeScript + Tailwind + **Framer Motion** for page transitions. Five lazy-loaded pages. State/fetching via `@tanstack/react-query`. Uses **pnpm** (not npm).

**Key frontend files:**
| Path | Role |
|------|------|
| `src/lib/api.ts` | Typed Axios client for all backend endpoints |
| `src/hooks/useEntries.ts` | TanStack Query hooks for journal CRUD |
| `src/hooks/useNarrative.ts` | TanStack Query hooks for chapters + generate |
| `src/hooks/useSSE.ts` | EventSource hook with auto-reconnect |
| `src/hooks/useAudioRecorder.ts` | MediaRecorder API hook (state: idle/recording/done) |
| `src/components/WanderingCharacter.tsx` | Animated SVG filmmaker that wanders the viewport |
| `src/components/PageTransition.tsx` | Framer Motion blur+slide wrapper used by all pages |

**SSE event format** — the backend sends `data: {"event": "...", "data": {...}}` messages. All arrive as generic `onmessage` events (no named event types). The `useSSE` hook parses them and routes by `payload.event`.

**API proxy** — all frontend calls go to `/api/...` which Vite proxies to `http://localhost:8000` (strips `/api`). Same path pattern works in prod via nginx.

### External services (docker-compose)

| Service | Default port | Purpose |
|---------|-------------|---------|
| FastAPI backend | 8000 | REST API |
| Vite frontend | 5173 | Dev server |
| Ollama | 11434 | Local LLM (llama3.2 by default) |
| Whisper ASR | 9000 | Audio transcription |
| fal.ai | cloud | Image generation (set `FAL_KEY` in `.env`) |

### Configuration

All backend config comes from environment variables or `.env` (loaded by `pydantic-settings`). Key variables: `DATABASE_URL`, `OLLAMA_HOST`, `OLLAMA_NARRATIVE_MODEL`, `WHISPER_ASR_URL`, `FAL_KEY`, `APP_ENV` (`development` / `production`). `APP_ENV=production` hides `/docs` and `/redoc`.

### Database

SQLite with async aiosqlite driver. Alembic manages migrations (config in `backend/alembic.ini`). Tests use an in-memory SQLite DB with per-test transaction rollback for isolation (see `tests/conftest.py`).
