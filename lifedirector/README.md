<div align="center">

# LifeDirector

**AI-powered personal narrative engine — transform your daily journal into a cinematic story.**

[![CI](https://github.com/your-org/lifedirector/actions/workflows/ci.yml/badge.svg)](https://github.com/your-org/lifedirector/actions/workflows/ci.yml)
[![CD](https://github.com/your-org/lifedirector/actions/workflows/cd.yml/badge.svg)](https://github.com/your-org/lifedirector/actions/workflows/cd.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-amber.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://python.org)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.5-blue.svg)](https://typescriptlang.org)
[![pnpm](https://img.shields.io/badge/pnpm-10-orange.svg)](https://pnpm.io)

<br/>

> *Write your scenes. Watch your life become a film.*

<br/>

</div>

---

## What is LifeDirector?

LifeDirector takes your journal entries — text or voice — and uses a **local Ollama LLM** to craft them into beautifully written cinematic chapters with dramatic arc structure. Every day you write, your story evolves: beginning, rising action, climax, falling action, resolution.

- Write or dictate your journal entries
- An AI director (Ollama / llama3.2) transforms them into a narrative chapter in your chosen cinematic style — drama, thriller, romance, coming-of-age, documentary
- Images are generated via fal.ai (SDXL) to accompany each chapter
- A wandering filmmaker character roams your screen to set the mood

Everything runs locally. No cloud LLM required.

---

## Architecture

> **[View interactive diagram on Excalidraw](https://excalidraw.com/#json=XakRc4ptGh9Lipkz2Rnxs,z4AMntx4_0Z9GxA41cpzmA)**

The system is split into three layers:

```
┌──────────────────────────── Browser / Client ────────────────────────────┐
│  React 18 + Vite + TypeScript  ·  TanStack Query  ·  Framer Motion       │
│                                                                           │
│  Journal Page     Narrative Page    Timeline     useSSE      Axios /api  │
│  + Audio Rec.     + SSE stream      + Recharts   auto-reconnect          │
└────────────────────────── Vite proxy / Nginx ─────────────────────────────┘
                                      │
┌──────────────────────────── FastAPI Backend :8000 ──────────────────────────┐
│  Routers: /entries  /chapters  /events (SSE)  /mlops  /health              │
│  Rate limiter (slowapi) · SQLAlchemy async · Alembic migrations             │
│                                                                             │
│  Debounce Manager → NarrativeService → PromptRegistry                      │
│  Background Tasks → QualityScorer → DriftDetector                          │
│  SSE Manager (per-user event bus) ──────────────────────────► useSSE       │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
┌────────────────────── Data & AI Services (Docker Compose) ───────────────────┐
│  SQLite + aiosqlite    Ollama :11434       Whisper ASR :9000   fal.ai        │
│  (users, entries,      llama3.2            audio transcription  SDXL image   │
│   chapters, scores)    token streaming     local container      generation   │
└──────────────────────────────────────────────────────────────────────────────┘
```

### Key data flows

| Flow | Path |
|------|------|
| **Journal entry** | Browser → `POST /entries` → SQLite → Debounce (300 s) |
| **Voice transcription** | Audio upload → Background task → Whisper ASR → SSE `transcription.complete` |
| **Narrative generation** | Debounce fires → NarrativeService → Ollama (streaming) → SSE `narrative.token` per token → `narrative.complete` |
| **Image generation** | NarrativeService → fal.ai (async) → `image_url` stored in chapter |
| **Quality monitoring** | Chapter saved → QualityScorer → DriftDetector → `GET /mlops/drift` |
| **SSE feedback** | SSE Manager → `EventSource /api/events` → useSSE hook → React state |

---

## Features

| Category | Details |
|----------|---------|
| **Journaling** | Rich text editor, mood slider (0–100%), tag system, word count |
| **Voice recording** | In-browser MediaRecorder, live waveform animation, WebM/MP4 fallback |
| **AI narrative** | Ollama LLM, 5 cinematic styles, 5-step story arc cycling |
| **Streaming UI** | Token-by-token chapter preview via Server-Sent Events |
| **Timeline** | Mood trend chart (Recharts), chapter cards with arc indicators |
| **MLOps** | Per-chapter quality scores, 4-week rolling drift detection |
| **Prompt versioning** | `PromptRegistry` — create / activate / roll back prompt versions |
| **Animations** | Framer Motion page transitions, wandering SVG filmmaker character |

---

## Tech Stack

### Backend

| Library | Purpose |
|---------|---------|
| FastAPI 0.115 | Async REST API + SSE |
| SQLAlchemy 2 + aiosqlite | Async ORM + SQLite |
| Alembic | Database migrations |
| Pydantic v2 + pydantic-settings | Validation + config |
| slowapi | Per-IP rate limiting |
| ollama-python | Local LLM client |
| fal-client | Cloud image generation |
| sse-starlette | Server-Sent Events |
| structlog | Structured logging |

### Frontend

| Library | Purpose |
|---------|---------|
| React 18 + TypeScript | UI framework |
| Vite 5 | Dev server + bundler |
| Tailwind CSS 3 | Utility-first styling |
| Framer Motion 12 | Page transitions + animations |
| TanStack React Query 5 | Data fetching + caching |
| Axios | HTTP client |
| Recharts | Mood timeline chart |
| Vitest + RTL | Unit tests |
| Playwright | E2E tests |

### Infrastructure

| Tool | Purpose |
|------|---------|
| Docker Compose | Local dev stack |
| Nginx | Production reverse proxy |
| GitHub Actions | CI (lint + test + build) / CD (GHCR image push) |
| Ollama | Local LLM runtime |
| Whisper (faster-whisper) | Local audio transcription |

---

## Getting Started

### Prerequisites

- Docker + Docker Compose v2
- (Optional) `FAL_KEY` from [fal.ai](https://fal.ai) for image generation

### 1. Clone and configure

```bash
git clone https://github.com/your-org/lifedirector.git
cd lifedirector

# Copy example env
cp backend/.env.example backend/.env
# Set FAL_KEY=your_key if you want chapter images
```

### 2. Start the stack

```bash
docker compose up -d
```

This starts: FastAPI `:8000` · Vite dev server `:5173` · Ollama `:11434` · Whisper `:9000`

### 3. Pull the LLM model

```bash
docker compose exec ollama ollama pull llama3.2
```

### 4. Open the app

```
http://localhost:5173
```

Write your first journal entry, then click **Generate Chapter** to see your cinematic narrative.

---

## Development

### Backend

```bash
cd backend
pip install -e ".[dev]"

pytest                                          # all tests
pytest tests/test_entries_api.py -v            # single file
pytest tests/test_entries_api.py::test_create_entry_text_only -v  # single test

ruff check src/        # lint
black src/             # format
mypy src/              # type check

alembic upgrade head                           # apply migrations
alembic revision --autogenerate -m "desc"     # new migration
```

### Frontend

```bash
cd frontend
pnpm install

pnpm dev           # Vite dev server :5173
pnpm test          # Vitest unit tests (56 tests)
pnpm lint          # ESLint (0 warnings allowed)
pnpm build         # TypeScript check + production bundle
pnpm e2e           # Playwright end-to-end tests
```

### Checkpoint validation

```bash
bash scripts/checkpoint_0.sh   # verify all services are healthy
```

---

## Project Structure

```
lifedirector/
├── backend/
│   ├── src/lifedirector/
│   │   ├── routers/          # entries, chapters, events, mlops, health
│   │   ├── services/
│   │   │   ├── narrative.py      # LLM pipeline + debounce manager
│   │   │   ├── prompt_registry.py
│   │   │   ├── quality_scorer.py
│   │   │   ├── drift_detector.py
│   │   │   └── sse.py
│   │   ├── models/           # SQLAlchemy ORM models
│   │   ├── config.py         # pydantic-settings config
│   │   └── database.py       # async engine + get_db dependency
│   └── tests/                # pytest async test suites
│
├── frontend/
│   ├── src/
│   │   ├── pages/            # Home, Journal, Narrative, Timeline, Settings
│   │   ├── components/       # WanderingCharacter, PageTransition
│   │   ├── hooks/            # useEntries, useNarrative, useSSE, useAudioRecorder
│   │   └── lib/api.ts        # typed Axios client
│   └── src/test/             # Vitest + RTL test suites
│
├── nginx/                    # Production reverse proxy config
├── .github/workflows/        # ci.yml + cd.yml
└── docker-compose.yml
```

---

## CI / CD

### Continuous Integration

Every push to `main` or `develop`, and every pull request, runs:

```
Backend                          Frontend
├── ruff lint                    ├── eslint (0 warnings)
├── black format check           ├── vitest run (56 tests)
├── mypy type check              └── tsc + vite build
└── pytest + coverage
```

### Continuous Deployment

On push to `main` (or version tags `v*.*.*`), Docker images are built and pushed to GitHub Container Registry:

```
ghcr.io/<owner>/lifedirector-backend:sha-<hash>
ghcr.io/<owner>/lifedirector-frontend:sha-<hash>
```

Tag a release to trigger the gated `production` deployment job:

```bash
git tag v1.0.0 && git push --tags
```

---

## Configuration

All backend settings come from environment variables (`.env` file in `backend/`):

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite+aiosqlite:///./data/lifedirector.db` | Database connection |
| `OLLAMA_HOST` | `http://ollama:11434` | Ollama service URL |
| `OLLAMA_NARRATIVE_MODEL` | `llama3.2` | LLM model name |
| `WHISPER_ASR_URL` | `http://whisper:9000` | Whisper service URL |
| `FAL_KEY` | — | fal.ai API key (optional) |
| `APP_ENV` | `development` | `production` hides `/docs` |
| `NARRATIVE_DEBOUNCE_SECONDS` | `300` | Delay before generating after last entry |
| `AUDIO_DIR` | `./data/audio` | Upload directory for audio files |

---

## Production

```bash
docker compose -f docker-compose.prod.yml up -d
```

Production mode adds Nginx reverse proxy, removes volume mounts, and sets `APP_ENV=production`.

---

## Roadmap

- [ ] JWT authentication (currently stubbed as `user_id=1`)
- [ ] Multi-user support
- [ ] Chapter image regeneration UI
- [ ] Export narrative as PDF / EPUB
- [ ] Mobile-optimised layout
- [ ] Prompt A/B testing via PromptRegistry

---

<div align="center">

Built with curiosity, caffeine, and a love of cinema.

*Your life deserves a director's cut.*

</div>
