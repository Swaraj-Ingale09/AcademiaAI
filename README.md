# AcademiaAI

> **Academic integrity platform** — plagiarism detection, AI authorship classification, grammar correction, paraphrasing, citation generation, document comparison, and writing analysis. Built for students, educators, and institutions.

[![CI/CD](https://github.com/Swaraj-Ingale09/AcademiaAI/actions/workflows/ci.yml/badge.svg)](https://github.com/Swaraj-Ingale09/AcademiaAI/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Docker](https://img.shields.io/badge/Docker-Ready-blue)](docker-compose.yml)
[![Python](https://img.shields.io/badge/Python-3.12%2B-blue)](backend/requirements.txt)
[![Node](https://img.shields.io/badge/Node-20%2B-green)](frontend/package.json)
[![React](https://img.shields.io/badge/React-18-61dafb)](frontend/package.json)

---

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Quick Start](#quick-start)
- [Development](#development)
- [Production Deployment](#production-deployment)
- [API Documentation](#api-documentation)
- [Testing](#testing)
- [Project Structure](#project-structure)
- [Environment Variables](#environment-variables)
- [Contributing](#contributing)
- [License](#license)

---

## Features

| Module | Capability |
|--------|------------|
| **Plagiarism Check** | Fingerprint-based + multi-engine scholarly search (CrossRef, OpenAlex, Semantic Scholar, CORE.ac.uk) + semantic similarity; side-by-side diff view; downloadable PDF reports |
| **AI Detection** | sklearn classifier (perplexity/burstiness/features) + Groq LLM fallback; confidence scoring; sentence-level heatmap |
| **Grammar Check** | LanguageTool rule engine + LLM hybrid correction; diff preview; one-click accept/reject; rewrite history |
| **Paraphraser / Humanizer** | Multi-mode (academic, creative, concise, fluent); tone control; before/after comparison |
| **Format Verifier** | APA/MLA/Chicago/IEEE structure validation; citation style checks; heading hierarchy; reference list audit |
| **Citation Generator** | Crossref + Semantic Scholar + OpenAlex lookup; DOI/ISBN/arXiv/URL input; BibTeX/RIS/APA/MLA export |
| **Research Search** | Unified scholarly search across Crossref, Semantic Scholar, OpenAlex, Google Scholar |
| **Document Compare** | Two-document semantic + structural diff; similarity score; citation overlap; section mapping |
| **Writing Analysis** | Readability (Flesch-Kincaid, Gunning Fog, SMOG), vocabulary diversity, sentence variety, coherence, tone |
| **Scan History** | Paginated, filterable dashboard; re-run, share, export; per-scan metadata |
| **Auth & Accounts** | Email/password + JWT (access/refresh in HttpOnly cookies); email verification; password reset; rate limiting; account lockout; role-based access (student, advisor, admin) |
| **LTI 1.3** | Tool Provider for LMS integration (Canvas, Brightspace, Moodle, Blackboard) |

---

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Nginx     │────▶│  Frontend   │────▶│   Backend   │
│  (SSL, LB)  │     │  (React/TS) │     │  (Django)   │
└─────────────┘     └─────────────┘     └──────┬──────┘
                                               │
                    ┌─────────────┐     ┌──────▼──────┐     ┌─────────────┐
                    │   Celery    │◀───▶│    Redis    │     │  Postgres   │
                    │  (workers)  │     │  (broker)   │     │  (primary)  │
                    └──────┬──────┘     └─────────────┘     └─────────────┘
                           │
                    ┌──────▼──────┐
                    │ Celery Beat │
                    │ (scheduler) │
                    └─────────────┘
```

**Key Design Decisions**

- **Separate migration container** — runs `manage.py migrate` before backend/celery start; guarantees schema readiness
- **Dedicated Celery queues** — `scans` (heavy ML), `maintenance` (cleanup/retention), `celery` (default)
- **Healthchecks on every service** — DB, Redis, backend `/api/health/`, Flower dashboard
- **Resource limits** — memory caps per container (backend 1G, celery 1G, beat 256M, flower 256M, frontend 128M, nginx 128M)
- **Security-first** — non-root users in Docker, secret injection via env (never baked), python-magic file validation, rate limiting, audit logging

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| **Backend** | Django 5.0, DRF 3.15, SimpleJWT, django-cors-headers, django-environ, django-redis, django-filter, django-ratelimit |
| **Async/Tasks** | Celery 5.3, Redis 7, django-celery-beat, django-celery-results, celery-redbeat |
| **Database** | PostgreSQL 16 (psycopg2-binary), django-db-geventpool (connection pooling) |
| **AI/ML** | Groq (gpt-oss-120b primary, Qwen3 fallback), LanguageTool, scikit-learn, numpy, joblib, pdfplumber, python-docx, PyPDF2, citeproc-py |
| **Search/Metadata** | Crossref, Semantic Scholar, OpenAlex, CORE.ac.uk |
| **Monitoring** | Sentry, Prometheus/client, django-prometheus, python-json-logger, Flower |
| **API Docs** | drf-spectacular (OpenAPI 3) |
| **Frontend** | React 18, TypeScript 5.6, Vite 6, TanStack Query 5, Zustand, React Router 6 |
| **UI/Animation** | Tailwind CSS 3.4, Framer Motion 11, GSAP 3.15, Three.js + @react-three/fiber + postprocessing |
| **Forms/Validation** | React Hook Form + Zod |
| **Testing** | pytest + pytest-django + factory-boy + faker (backend); vitest + MSW + RTL (frontend) |
| **CI/CD** | GitHub Actions (test, lint, docker build) |
| **Infra** | Docker Compose, Nginx (reverse proxy, SSL termination, static/media) |

---

## Quick Start

### Prerequisites

- Docker Desktop / Docker Engine + Compose plugin
- Git
- (Optional) `make` for shortcuts

### 1. Clone & Configure

```bash
git clone https://github.com/Swaraj-Ingale09/AcademiaAI.git
cd AcademiaAI

# Copy env templates and fill in secrets
cp .env.example .env
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env

# Edit .env files — at minimum set POSTGRES_PASSWORD, GROQ_API_KEY, JWT_SIGNING_KEY, SECRET_KEY
```

### 2. Launch (Automated)

```bash
# Makes .env files, starts DB/Redis, runs migrations, creates admin, collects static, brings up all services
chmod +x scripts/setup.sh
./scripts/setup.sh
```

### 3. Access

| Service | URL |
|---------|-----|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000/api/ |
| API Docs (Spectacular) | http://localhost:8000/api/docs/ |
| Django Admin | http://localhost:8000/admin/ |
| Flower (Celery monitor) | http://localhost:5555/ |

> **Admin credentials** are printed at the end of `setup.sh` output. Save them — they're shown once.

---

## Development

### Backend (Django)

```bash
cd backend
python -m venv venv && source venv/bin/activate  # or .\venv\Scripts\Activate.ps1 on Windows
pip install -r requirements.txt

# Run with auto-reload (requires running postgres/redis — use docker compose up -d db redis)
DEBUG=True python manage.py runserver 0.0.0.0:8000

# Celery worker (separate terminal)
celery -A config worker -l info -Q scans,maintenance,celery

# Celery beat (separate terminal)
celery -A config beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler
```

### Frontend (Vite + React)

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173 (proxies to backend :8000)
npm run build        # production build to dist/
npm run test         # vitest watch mode
npm run test:run     # single run + coverage
npm run lint         # eslint
```

### Docker (Full Stack)

```bash
# Build all images
docker compose build

# Up (detached)
docker compose up -d

# Logs
docker compose logs -f backend
docker compose logs -f frontend

# Down
docker compose down -v  # -v removes volumes (DB data)
```

---

## Production Deployment

### 1. Server Requirements

- Linux (Ubuntu 22.04+ recommended)
- Docker Engine + Compose
- 4 GB+ RAM, 2 vCPU minimum
- Domain with DNS A record pointing to server
- (Recommended) Object storage for media (S3/GCS/Azure Blob)

### 2. Configure Production Secrets

```bash
# On server
cp .env.example .env
cp backend/.env.example backend/.env
# Edit with STRONG secrets:
#   POSTGRES_PASSWORD, SECRET_KEY, JWT_SIGNING_KEY, GROQ_API_KEY
#   CORS_ALLOWED_ORIGINS=https://yourdomain.com
#   ENVIRONMENT=production
#   DEBUG=False
#   ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com
#   FLOWER_USER=admin FLOWER_PASSWORD=strong-password
```

### 3. SSL Certificates

Place certs in `nginx/certs/` (or use Let's Encrypt via certbot + volume mount):

```
nginx/certs/
├── fullchain.pem
└── privkey.pem
```

Update `nginx/nginx.conf` SSL paths if needed.

### 4. Deploy

```bash
docker compose -f docker-compose.yml up -d --build

# Verify
docker compose ps
docker compose logs -f backend | head -50
curl -f http://localhost:8000/api/health/
```

### 5. Backup Strategy

- **PostgreSQL**: `pg_dump` via cron to offsite storage
- **Redis**: RDB/AOF snapshots (configured in `redis` service command)
- **Media/Static**: Versioned in object storage or rsync'd

---

## API Documentation

Interactive OpenAPI 3 docs at **`/api/docs/`** (Swagger UI) and **`/api/redoc/`** (ReDoc) when `DEBUG=True` or `ENVIRONMENT=development`.

### Key Endpoints

| Area | Endpoints |
|------|-----------|
| **Auth** | `POST /api/auth/register/`, `POST /api/auth/login/`, `POST /api/auth/token/refresh/`, `POST /api/auth/logout/`, `POST /api/auth/verify-email/`, `POST /api/auth/send-reset/`, `POST /api/auth/verify-reset-code/`, `POST /api/auth/complete-reset/` |
| **Plagiarism** | `POST /api/plagiarism/check/`, `GET /api/plagiarism/history/`, `GET /api/plagiarism/{id}/`, `GET /api/plagiarism/report/{id}/`, `GET /api/plagiarism/report/{id}/download/` |
| **AI Detection** | `POST /api/plagiarism/ai-detect/` |
| **Grammar** | `POST /api/plagiarism/grammar/`, `GET /api/plagiarism/grammar-checks/` |
| **Paraphraser** | `POST /api/plagiarism/paraphrase/`, `GET /api/plagiarism/rewrite-history/` |
| **Humanizer** | `POST /api/plagiarism/humanize/` |
| **Format Check** | `POST /api/documents/check-format/` |
| **Citations** | `POST /api/documents/citations/create/`, `GET /api/documents/citations/`, `GET /api/documents/citations/search/` (powers Research search), `POST /api/documents/citations/verify/` |
| **Documents** | `POST /api/documents/`, `GET /api/documents/`, `POST /api/documents/generate/` |
| **Writing Analysis** | `POST /api/writing/analyze/`, `POST /api/writing/compare/` |
| **Health** | `GET /api/health/` |

Authentication: `Authorization: Bearer <access_token>` (HttpOnly cookie also supported).

---

## Testing

### Backend

```bash
cd backend
# Unit + integration (requires postgres/redis)
pytest -v --cov=apps --cov=plagiarism --cov=documents --cov=accounts --cov-report=term-missing

# Specific suites
pytest tests/test_security.py -v
pytest tests/test_ai_detection.py -v
```

### Frontend

```bash
cd frontend
npm run test:run       # single run + coverage
npm run test           # watch mode
```

### CI Pipeline

Runs on every push to `main`/`develop` and PRs to `main`:

1. **test-backend** — pytest + coverage (Codecov upload)
2. **test-frontend** — vitest + coverage + build
3. **lint** — ruff (Python)
4. **build-docker** — `docker compose build` + smoke test (main branch only)

---

## Project Structure

```
AcademiaAI/
├── .github/workflows/ci.yml       # GitHub Actions CI/CD
├── backend/                       # Django project
│   ├── accounts/                  # Auth, users, verification, lockout
│   ├── config/                    # Settings, wsgi/asgi, celery, urls
│   ├── core/                      # Audit, middleware, permissions, pagination, retention
│   ├── documents/                 # Upload, parsing, citations, standards check
│   ├── lti/                       # LTI 1.3 tool provider
│   ├── ml/                        # AI detector (sklearn model + Groq fallback)
│   ├── plagiarism/                # Scan engine, Groq, grammar, reports
│   ├── services/                  # External integrations (Crossref, Semantic Scholar, etc.)
│   ├── templates/                 # Email templates
│   ├── tests/                     # Pytest suite
│   ├── Dockerfile
│   ├── requirements.txt
│   └── manage.py
├── frontend/                      # React + TypeScript + Vite
│   ├── public/                    # Static assets, SW, manifest
│   ├── src/
│   │   ├── components/            # UI, landing, motion, effects
│   │   ├── hooks/                 # TanStack Query wrappers per feature
│   │   ├── pages/                 # Route-level pages
│   │   ├── scenes/                # Three.js cinematic hero
│   │   ├── services/              # Axios API client
│   │   ├── stores/                # Zustand (auth, theme)
│   │   ├── styles/                # Cinematic CSS variables
│   │   ├── test/                  # Vitest + MSW + RTL
│   │   ├── types/                 # TypeScript interfaces
│   │   └── utils/                 # Helpers
│   ├── Dockerfile
│   ├── package.json
│   └── vite.config.ts
├── nginx/nginx.conf               # Reverse proxy, SSL, static/media
├── scripts/setup.sh               # Automated bootstrap
├── docker-compose.yml             # Full stack orchestration
├── .env.example                   # Root env template
├── ENGINEERING_AUDIT_AND_FIX_PLAN.md
├── COMPREHENSIVE_IMPROVEMENTS_ROADMAP.txt
├── PROJECT_2_ADVANCED_UPGRADE_PLAN.txt
├── DESIGN.md                      # Design system tokens
├── LICENSE                        # MIT
├── .gitignore
├── .gitattributes
└── README.md
```

---

## Environment Variables

### Root (`.env`)

| Variable | Required | Description |
|----------|----------|-------------|
| `POSTGRES_PASSWORD` | **Yes** | PostgreSQL password (strong, 32+ chars) |
| `FLOWER_USER` | No | Flower basic auth username (default: `admin`) |
| `FLOWER_PASSWORD` | No | Flower basic auth password (default: `changeme`) |

### Backend (`backend/.env`)

| Variable | Required | Description |
|----------|----------|-------------|
| `SECRET_KEY` | **Yes** | Django secret (50+ random chars) |
| `DEBUG` | No | `True`/`False` (default: `False`) |
| `ENVIRONMENT` | No | `development` \| `production` |
| `ALLOWED_HOSTS` | **Yes** (prod) | Comma-separated hostnames |
| `DATABASE_URL` | **Yes** | `postgres://user:pass@host:5432/db` |
| `REDIS_URL` | **Yes** | `redis://host:6379/0` |
| `CELERY_BROKER_URL` | **Yes** | `redis://host:6379/1` |
| `CELERY_RESULT_BACKEND` | **Yes** | `redis://host:6379/2` |
| `JWT_SIGNING_KEY` | **Yes** | JWT signing secret (50+ chars) |
| `CORS_ALLOWED_ORIGINS` | **Yes** | Comma-separated origins (e.g., `https://app.example.com`) |
| `GROQ_API_KEY` | **Yes** | Groq API key for LLM features |
| `GROQ_MODEL` / `GROQ_MODEL_FALLBACK` | No | LLM model overrides (default: `openai/gpt-oss-120b` → `qwen/qwen3.8-27b`) |
| `GROQ_DAILY_REQUEST_LIMIT` | No | Org-level daily LLM guard in Redis (default: `100`, `0` disables) |
| `GRAMMAR_ENGINE` | No | `hybrid` (default: LanguageTool + LLM fallback) \| `languagetool` \| `llm` |
| `CITATION_ENGINE` | No | `auto` (default: offline CSL styles) \| `internal` \| `citeproc` \| `llm` |
| `SEMANTIC_SCHOLAR_API_KEY` | No | Free key from semanticscholar.org (higher rate limits) |
| `CORE_API_KEY` | No | Free key from core.ac.uk (adds the CORE.ac.uk search engine) |
| `SENTRY_DSN` | No | Sentry DSN for error tracking |

### Frontend (`frontend/.env`)

| Variable | Required | Description |
|----------|----------|-------------|
| `VITE_API_BASE_URL` | **Yes** | Backend API base (e.g., `https://api.example.com/api`) |
| `VITE_WS_BASE_URL` | No | WebSocket base for real-time (optional) |

> **Never commit real `.env` files.** Templates (`.env.example`) are tracked; actual `.env` files are gitignored.

---

## Contributing

1. Fork the repo
2. Create a feature branch: `git checkout -b feat/your-feature`
3. Follow **Conventional Commits**: `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`
4. Write tests for new functionality
5. Ensure CI passes: `ruff check .` (backend), `npm run lint` (frontend), `pytest`, `npm run test:run`
6. Open a PR with a clear description

### Code Style

- **Python**: Ruff (line length 100, target py312), type hints encouraged
- **TypeScript/React**: ESLint + Prettier (via Vite), strict TS config
- **Git**: LF line endings (enforced by `.gitattributes`), no trailing whitespace

---

## License

[MIT License](LICENSE) — Copyright (c) 2024 Swaraj Ingale (swarajingale33@gmail.com)

---

## Acknowledgments

- **Groq** for blazing-fast LLM inference
- **Crossref, Semantic Scholar, OpenAlex** for open scholarly metadata
- **Django, DRF, Celery, React, Vite, Tailwind, Three.js** communities
- Inspired by the engineering rigor of **Stripe's** design system and operational practices