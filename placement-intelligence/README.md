# AI Placement Intelligence Platform

Production-structured platform over your existing `placement_agent` PostgreSQL DB:
conversational company intelligence, resume understanding, and explainable ranked
recommendations. FastAPI + LangGraph + pgvector-ready embeddings + React/TS frontend.

## What's verified

The backend **boots and runs with zero external services**. Health-checks each component;
every endpoint responds. Plug in Postgres / Grok / Redis and each subsystem lights up.
`pytest` passes (8/8). Verified on Python 3.12.

## Graceful degradation (why it "just runs")

| Missing | Behaviour |
|---|---|
| No Postgres | data endpoints return a clean **503** (not a crash); `/chat` still answers |
| No `XAI_API_KEY` | LLM falls back to an offline **mock** provider |
| No `sentence-transformers` | embeddings fall back to a deterministic **hash** embedder |
| No Redis | cache falls back to **in-memory** |

## Run the backend (Windows / VS Code)

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
# .env is already present (copied from .env.example). Edit if needed.
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs (Swagger) and http://localhost:8000/health.

## ⚠️ One required step to use YOUR real data

The code does not guess your table/column names. Print your real schema:

```bash
python -m app.db.introspect
```

Then edit **`app/db/schema_map.py`** so `table` and each column match your DB.
Once mapped, `/companies`, `/search`, `/compare`, `/recommend`, `/analytics` work against
your data with no other changes. (Send me your `\d+` output and I'll fill this exactly.)

## Enable the real (non-fallback) stack

```bash
pip install sentence-transformers pdfplumber   # real embeddings + PDF parsing
# set XAI_API_KEY in .env                       # real Grok reasoning
# start Redis (or use docker compose)           # real cache
```

## Run the frontend

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173  (proxies /api -> :8000)
```

## Docker (full stack incl. pgvector + redis)

```bash
cd deploy
docker compose up --build
```

## Tests

```bash
cd backend && pytest -q
```

## Endpoints

`POST /chat` · `POST /resume/upload` · `POST /recommend` · `POST /compare` ·
`GET /companies` · `GET /companies/{id}` · `GET /search` · `GET /analytics` · `GET /health`

## Architecture (see the blueprint doc)

API → Service → Repository → Postgres. LangGraph supervisor routes intents; LLM is a
last resort (structured retrieval never calls it). Recommendation = hard eligibility
filter → multi-signal feature scoring → explainable weighted rank → optional LLM re-rank.
Providers (LLM / embeddings / cache) are swappable behind interfaces.

## Scope note

Backend is the verified, runnable core. The frontend is a functional starter shell
(chat + company explorer); the remaining blueprint pages (recommendation dashboard,
comparison, analytics, history) are wired to the same API and are the natural next build.
