# AI Placement Intelligence Platform — Engineering Blueprint (v1)

> A production-grade system that turns a structured PostgreSQL placement dataset into an
> intelligent platform: conversational company intelligence, resume understanding, and
> explainable, ranked company recommendations with skill-gap roadmaps.

This document is a design blueprint, not code. It states the architecture, justifies every
non-obvious decision, and ends with a self-critique + iteration section. Where I diverged from
the original spec, the reasoning is called out inline as **[Design decision]**.

---

## 0. Executive summary of changes from the original spec

| Original spec | Decision | Why |
|---|---|---|
| FAISS first, pgvector later | **pgvector from day one** | You already run Postgres as source of truth. FAISS = a second store to sync, no transactions, manual persistence. At thousands of rows, pgvector HNSW is trivially fast. Eliminates a whole migration. |
| "Multi-agent system" | **Supervisor router + deterministic sub-pipelines** (still LangGraph, still 3 agents) | LLM-as-default is slow, costly, non-deterministic. Deterministic-first with LLM fallback is the senior pattern and demos better. |
| (missing) | **Skill taxonomy / normalization service** added | Matching fails on "JS" vs "JavaScript" vs "Node". This is what makes matching *correct*, not just plausible. |
| Eligibility inside ranking | **Eligibility = hard pre-filter** | Recommending an ineligible company is a bug, not a low score. |
| Grok free tier | Kept, but **provider abstraction is real + local fallback for PII** | The API "free tier" is a train-on-inputs credit program; resume text is PII. |
| (missing) | **Offline eval harness + LLM cost/trace observability** | These are the resume differentiators that prove ML maturity. |

---

## 1. Product vision

A single platform where a university student can:
1. **Ask** natural-language questions about the placement dataset ("companies above 30 LPA hiring Chemical Engineering", "compare Rubrik and Microsoft").
2. **Upload** a resume and have it understood as structured data, not text.
3. **Receive** an explainable ranked list of companies they are *eligible for and competitive at*, with match score, strengths, weaknesses, missing skills, and a concrete learning roadmap.

Design north stars: **accuracy > cleverness**, **cheap by default** (LLM only when it earns its keep), **explainable** (every score decomposes into human-readable reasons), **replaceable parts** (LLM, embedder, cache all behind interfaces).

---

## 2. Feature list

**Company Intelligence**
- NL → structured retrieval (search, filter, compare, rank)
- Eligibility checking against a specific student profile
- Interview-process explanation and difficulty estimation
- Hiring-trend analytics by year / department / CTC band

**Resume Understanding**
- PDF → text → validated structured profile (skills, projects, experience, education, PoR, research, certifications, languages)
- Skill normalization into the canonical taxonomy
- Structured + embedded representation stored for reuse

**Recommendation Engine (flagship)**
- Hard eligibility filtering
- Multi-signal feature scoring (skill overlap, semantic fit, salary fit, recency/trend, selectivity)
- Explainable weighted ranking + optional LLM re-rank of top-K
- Match score, strengths/weaknesses, missing skills, skill-gap, learning roadmap

**Platform**
- Conversation history + memory
- Analytics dashboard
- Recommendation + query caching
- Offline evaluation harness, LLM tracing, cost/latency metrics

---

## 3. High-level architecture

```
                         ┌────────────────────────────────────────────┐
   React/TS/Vite  ──────▶│                 FastAPI (async)             │
   (Linear-style UI)     │  API layer → Service layer → Repository     │
                         │        │            │            │          │
                         │   Orchestration  Domain logic   DB access   │
                         └────────┼────────────┼────────────┼──────────┘
                                  │            │            │
                     ┌────────────▼───┐  ┌─────▼──────┐  ┌──▼─────────────┐
                     │ LangGraph      │  │ Skill      │  │ PostgreSQL     │
                     │ Supervisor +   │  │ Taxonomy   │  │ + pgvector     │
                     │ 3 sub-graphs   │  │ Service    │  │ (source of     │
                     │ (Company /     │  └────────────┘  │  truth)        │
                     │  Resume /      │                  └────────────────┘
                     │  Recommend)    │  ┌────────────┐  ┌────────────────┐
                     └───────┬────────┘  │ LLM        │  │ Redis          │
                             │           │ Provider   │  │ (cache/memory/ │
                     ┌───────▼────────┐  │ (abstract) │  │  rate-limit)   │
                     │ Embedding      │  └────────────┘  └────────────────┘
                     │ Provider       │  ┌────────────────────────────────┐
                     │ (abstract)     │  │ Observability: tracing, cost,  │
                     └────────────────┘  │ agent logs, eval harness       │
                                         └────────────────────────────────┘
```

**Layering (Clean Architecture):** API → Service → Repository → DB. Agents/orchestration live at
the service layer as an application concern; they call repositories, never the DB directly.
LLM and Embedding providers are injected interfaces so no business logic imports a vendor SDK.

---

## 4. Low-level architecture & module boundaries

- **API layer** — FastAPI routers, request/response Pydantic schemas, dependency wiring, error
  translation (domain exception → HTTP). No logic here.
- **Service layer** — use-cases: `ChatService`, `ResumeService`, `RecommendationService`,
  `CompanyService`, `AnalyticsService`. Orchestrates repositories, taxonomy, providers, cache.
- **Orchestration** — LangGraph supervisor + three sub-graphs. Each node is a pure-ish function
  taking typed state; side effects go through injected services.
- **Repository layer** — one repository per aggregate (`CompanyRepository`, `ResumeRepository`,
  `RecommendationCacheRepository`, `ConversationRepository`, `EmbeddingRepository`). SQL lives
  here only. Async SQLAlchemy 2.0 / `asyncpg`.
- **Providers** — `LLMProvider`, `EmbeddingProvider`, `CacheProvider` interfaces + concrete impls.
- **Domain models** — dataclasses/Pydantic for `StudentProfile`, `CompanyRecord`, `MatchResult`,
  `SkillGap`, `Recommendation`.

**SOLID application:** repositories depend on abstractions; services depend on provider
interfaces (DIP); each service is one reason-to-change (SRP); new LLM vendor = new impl, zero
edits to services (OCP).

---

## 5. Multi-agent workflow (honest framing)

**[Design decision]** This is a *supervisor-routed graph*, not autonomous agents. LangGraph gives
us typed shared state, conditional edges, retries, and a visualizable graph — all real value.
The "intelligence" is in routing and query planning, and the LLM is a **tool of last resort**.

```
                     ┌──────────────┐
        user input ─▶│  SUPERVISOR  │  intent classification (rules → tiny LLM fallback)
                     └──────┬───────┘
        ┌───────────────────┼─────────────────────┐
        ▼                   ▼                     ▼
 ┌────────────┐     ┌──────────────┐      ┌────────────────┐
 │  COMPANY   │     │   RESUME     │      │ RECOMMENDATION │
 │  sub-graph │     │  sub-graph   │      │   sub-graph    │
 └─────┬──────┘     └──────┬───────┘      └───────┬────────┘
       │                   │                      │
   query plan →       parse → normalize →    filter → score →
   SQL/vector/hybrid  embed → persist        rank → (LLM re-rank)
       │                   │                      │
       └───────────────────┴──────────────────────┘
                           ▼
                    response assembler → cite sources, format
```

### Supervisor (router)
- **Tier 1 (free, instant):** rule/keyword + lightweight intent classifier. Most queries route
  here ("compare X and Y" → company.compare; "recommend" → recommendation).
- **Tier 2 (fallback):** small LLM classification only when Tier 1 is low-confidence.
- Emits a typed `Intent` + extracted `entities` (company names, CTC threshold, department, year).

### Company sub-graph — the query planner
Decides the retrieval mode **before** touching the LLM:
- **Structured/exact** (thresholds, filters, comparisons, "companies requiring Docker") → **SQL /
  metadata filter**. No LLM, no vectors.
- **Semantic/fuzzy** ("companies with a chill interview vibe", "similar to Rubrik") → **hybrid
  retrieval** (SQL pre-filter + vector rerank).
- **Reasoning/summarization** ("explain the interview process", "why is this trend happening") →
  retrieve deterministically, **then** LLM to synthesize over retrieved facts only (grounded).

> Rule: *never* call the LLM for a query answerable by a `WHERE` clause.

### Resume sub-graph
Extract → structure → normalize → embed → persist (details in §9).

### Recommendation sub-graph
Consumes the student profile + candidate companies → filter → score → rank → optional LLM re-rank
(details in §10–11).

### Agent communication
Communication is via **typed LangGraph state**, not free-form text passing. State object:

```
GraphState {
  raw_input, intent, entities,
  student_profile?, candidate_companies?,
  retrieval_results?, ranked_results?,
  llm_calls: [trace...], errors: [...],
  final_response?
}
```
This keeps hand-offs debuggable and lets any node be unit-tested in isolation.

---

## 6. Data flow (end to end)

**Chat (company query):** UI → `POST /chat` → ChatService → Supervisor → Company sub-graph →
query planner picks SQL → CompanyRepository → (optional hybrid vector rerank) → response
assembler → cached in Redis (keyed by normalized query) → typed response → UI.

**Resume:** UI uploads PDF → `POST /resume/upload` → ResumeService → text extraction →
LLM-assisted structuring (validated) → skill normalization → embeddings → persisted profile +
`resume_id` returned.

**Recommendation:** UI → `POST /recommend {resume_id, filters}` → RecommendationService → load
profile → hard eligibility filter (SQL) → feature scoring → weighted rank → LLM re-rank top-K →
assemble reasons/roadmap → cache by `(resume_hash, filter_hash)` → return.

---

## 7. Knowledge layer — hybrid retrieval strategy

**[Design decision]** Retrieval mode is chosen by a **router**, not applied uniformly. Vector
search is used only when lexical/structured retrieval genuinely underperforms.

**Retrieval ladder (cheapest first):**
1. **Exact SQL / metadata filter** — numeric thresholds, enums, joins, comparisons. ~1–5 ms.
2. **Postgres full-text search** (`tsvector` + GIN) — keyword matches in JD / skills text.
3. **Hybrid** — SQL/metadata **pre-filter** to a candidate set, then **vector rerank** within it.
   This is the default for fuzzy queries: filtering first keeps recall high and vector cost low.
4. **Pure vector** — only for open-ended similarity where no good filter exists.

**Fusion:** when combining lexical + vector, use **Reciprocal Rank Fusion (RRF)** rather than
hand-tuned score addition — it's scale-free and robust across the two very different score
distributions.

**What we embed:** not the whole JD blob. We embed structured, targeted fields — a synthesized
"role card" (role + normalized required/preferred skills + responsibilities snippet) — so vectors
capture *matchable* signal, not boilerplate. One vector per company-role record.

**Why this design:** accuracy (exact facts stay exact), low latency (most queries never embed),
low LLM cost (retrieval is DB work), scalability (Postgres indexes), maintainability (one store).

---

## 8. Database design

Existing `placement_agent` is the single source of truth. **Do not alter existing schema.** New
tables are additive only, in the `public` schema, ideally under a clear naming prefix.

**Extension:** `CREATE EXTENSION IF NOT EXISTS vector;`

New/additive tables:

```
company_embeddings
  company_id            FK → existing company/placement PK
  role_card_text        text        -- the synthesized text that was embedded
  embedding             vector(384) -- all-MiniLM-L6-v2 dim
  model_version         text
  updated_at            timestamptz
  -- index: HNSW (vector_cosine_ops)

skill_taxonomy
  skill_id              serial pk
  canonical_name        text unique
  category              text        -- language / framework / tool / domain
skill_aliases
  alias                 text unique
  skill_id              FK → skill_taxonomy
skill_edges             -- relationships (Docker → containerization)
  src_skill_id, dst_skill_id, relation  -- e.g. 'requires', 'implies', 'part_of'

resume_profiles
  resume_id             uuid pk
  raw_text_ref          text        -- pointer/hash, NOT the raw PII by default
  structured_json       jsonb       -- validated parsed profile
  normalized_skills     int[]       -- FK → skill_taxonomy
  embedding             vector(384)
  created_at            timestamptz

conversation_history
  conversation_id, turn_index, role, content, intent, created_at

recommendation_cache
  cache_key             text pk     -- hash(resume, filters, model_version)
  payload               jsonb
  created_at, expires_at

agent_run_log           -- observability
  run_id, intent, path_taken, latency_ms, llm_calls, token_cost, error, created_at
```

**Sync guarantee:** because embeddings live in Postgres, a company + its vector are written in the
same transaction — no drift, unlike an external FAISS index.

---

## 9. Resume processing pipeline

```
PDF ─▶ text extraction ─▶ LLM-assisted structuring ─▶ schema validation
      (pdfplumber/PyMuPDF)  (JSON-only prompt)        (Pydantic; reject/repair)
   ─▶ skill normalization ─▶ embedding ─▶ persist (structured + vector)
      (taxonomy lookup)       (role-card of the student)
```

Key decisions:
- **Don't trust the LLM blindly.** LLM extracts into a **strict JSON schema**; output is validated
  by Pydantic. On validation failure → one repair pass → else flag for degraded/manual mode.
  Never treat resume as plain text (per spec), but never treat LLM JSON as trusted either.
- **Extraction is robust to bad PDFs.** Two-column/scanned resumes wreck naive extraction; detect
  low-text-yield and fall back to a layout-aware extractor before structuring.
- **Normalization is the payoff.** Extracted skills map through `skill_aliases` → canonical IDs.
  Unmapped skills are logged for taxonomy growth. This is what makes match scores meaningful.
- **PII stance:** store `structured_json` + skill IDs; store raw resume text only as a hash/pointer
  unless the user opts in. If an external LLM is used for structuring, route through the
  provider abstraction and prefer the local model for resume content (see §14).

---

## 10. Recommendation pipeline & ranking algorithm (flagship)

**[Design decision — honesty about cold start]:** with no historical outcome labels, this can't be
a *trained* learning-to-rank model on day one. It is a **transparent, tunable scoring function**
with a clean upgrade path to LTR once click/placement-outcome data exists. Saying this in an
interview signals maturity; pretending it's a trained ranker does not.

**Stage 1 — Hard eligibility filter (SQL, not scored):**
Drop any company where the student fails a *constraint*: CPI < cutoff, department/program not in
allowed set, hard skill prerequisites absent. Output: eligible candidate set only.

**Stage 2 — Feature computation** (per eligible company):
| Feature | Definition | Signal type |
|---|---|---|
| `skill_overlap` | weighted Jaccard of normalized required+preferred skills vs resume skills; required weighted higher; taxonomy edges give partial credit (Docker↔containerization) | structured |
| `semantic_fit` | cosine(student role-card, company role-card) | semantic |
| `salary_fit` | normalized CTC vs student's band/ambition (monotone, capped) | structured |
| `selectivity_fit` | how competitive the process is vs profile strength (avoid only-reach or only-safe) | structured |
| `recency_trend` | recency + hiring-volume trend for that company/role | structured |

**Stage 3 — Weighted linear score (explainable):**
```
score = Σ wᵢ · featureᵢ      (weights in config, not code)
```
Linear + normalized features = every recommendation **decomposes into human-readable reasons**
("+0.31 skill overlap, +0.12 salary fit, −0.08 missing Kubernetes"). Explainability is a feature,
not an afterthought.

**Stage 4 — LLM re-rank of top-K only (cost control):**
Take top ~15 by score, hand the LLM the *structured features* (not raw text) and ask it to
re-order and justify. LLM touches ≤15 items, never the full corpus → bounded cost/latency.

**Stage 5 — Explanation & roadmap generation:**
- Strengths/weaknesses = the top positive/negative feature contributions.
- **Missing skills / skill gap** = required company skills − student skills (via taxonomy).
- **Learning roadmap** = ordered path over `skill_edges` (learn prerequisites first), grouped by
  effort, tied to the specific target companies.

**Why not cosine-only (per spec):** cosine ignores eligibility, salary, trend, and required-vs-nice
distinctions, and can't explain itself. Here cosine is one of five signals, gated by hard filters.

**Upgrade path to real LTR:** log `(features, shown_rank, user_action, outcome)` in
`agent_run_log`; once enough data exists, fit LambdaMART/logistic re-ranker to learn the weights
that Stage 3 currently sets by hand — same features, same explanations, learned weights.

---

## 11. AI pipeline & LLM usage policy

- **LLM is opt-in per node**, gated by the router. Structured retrieval never calls it.
- **Grounding:** any LLM synthesis operates over retrieved facts passed in-context; the prompt
  forbids inventing companies/numbers. Reduces hallucination on a factual domain.
- **Prompt management:** prompts are versioned files in a `prompts/` module, not inline strings —
  so they're diffable, testable, and swappable per model.
- **Structured output:** JSON-only prompts + parse/validate + one repair retry.
- **Cost/trace:** every call logged with tokens, latency, model_version, cache-hit.

---

## 12. LLM provider abstraction

```
class LLMProvider(Protocol):
    async def complete(self, messages, *, json_schema=None, temperature=0.0) -> LLMResult: ...

GrokProvider(LLMProvider)     # default; model slug grok-4.3 / grok-4.5 (old *-fast slugs retired)
OpenAIProvider(LLMProvider)
GeminiProvider(LLMProvider)
ClaudeProvider(LLMProvider)
LocalProvider(LLMProvider)    # for PII-sensitive resume structuring
```
Chosen via config; injected into services. Business logic imports only the `Protocol`.
**Reliability:** wrap with retry+exponential backoff (Grok returns 429 on tier limits) and an
optional fallback provider. **Note the free-tier caveat:** xAI's API free credits run through the
data-sharing (train-on-inputs) program — so resume content should prefer `LocalProvider` or a paid
non-training endpoint. Reading the key from `.env` (`XAI_API_KEY`) as specified.

---

## 13. Embedding layer

- **Model:** `sentence-transformers/all-MiniLM-L6-v2` (384-dim, local, free, fast). Good choice —
  kept as-is.
- **Store:** **pgvector** (not FAISS). HNSW index, `vector_cosine_ops`.
- **Interface:** `EmbeddingProvider.embed(texts) -> list[vector]`; swapping models = new impl +
  re-embed job. `model_version` stored per row so mixed versions never silently corrupt search.
- **What's embedded:** synthesized role-cards (companies) and profile-cards (students), not raw
  blobs.

**[Design decision]** This removes the FAISS→pgvector migration entirely and gives transactional
consistency between data and its vectors.

---

## 14. Redis strategy

Use Redis only where it earns value (per spec):
- **Recommendation cache** — key `hash(resume, filters, model_version)`, TTL; the highest-value
  cache since recs are expensive.
- **Company query cache** — normalized NL query → response, short TTL.
- **Conversation memory / session state** — recent turns for context windowing.
- **Rate limiting** — protect the (limited) LLM free tier from abuse; token-bucket per session.
- **Hot company lookups** — frequently compared companies.

Not used for anything a single indexed SQL query already answers quickly.

---

## 15. API design

```
POST /chat                 { message, conversation_id? }            → grounded answer + sources
POST /resume/upload        multipart PDF                            → { resume_id, profile }
POST /recommend            { resume_id, filters? }                  → ranked recs + reasons + roadmap
POST /compare              { company_ids: [...] }                   → structured comparison
GET  /companies            ?filters(dept, ctc_min, skill, year...)  → paginated list
GET  /companies/{id}                                                → full record
GET  /search               ?q=...&mode=auto|sql|semantic            → hybrid results
GET  /analytics            ?dimension=year|dept|ctc                 → aggregates
GET  /conversations/{id}                                            → history
GET  /health /metrics                                               → ops
```
All async, typed Pydantic request/response, consistent envelope `{data, meta, errors}`,
domain-exception → HTTP mapping, pagination on list endpoints.

---

## 16. Backend architecture

- **FastAPI**, async end-to-end (`asyncpg`, async SQLAlchemy).
- **Repository pattern** (SQL isolated), **service layer** (use-cases), **DI** via FastAPI
  `Depends` / a small container.
- **Validation** at the edge (Pydantic), **domain exceptions** mapped centrally, **structured
  logging** (JSON logs, correlation/run IDs), **config** via pydantic-settings from `.env`.
- **Testing:** unit (services, scoring, taxonomy — pure functions, fully testable), repository
  tests against a test schema, contract tests on API, and the **eval harness** (§21).
- **Auth:** skipped in v1 per spec — but resume endpoints handle PII, so at minimum use
  per-session IDs and don't log raw resume text.

---

## 17. Frontend architecture

React + TypeScript + Vite + Tailwind, dark-mode, Linear/Vercel-grade polish.

- **State/data:** TanStack Query for server state; light Zustand/Context for UI.
- **Structure:** `pages/`, `features/` (chat, resume, recommend, compare, analytics),
  `components/ui/` (design system), `lib/api` (typed client generated from OpenAPI).
- **Pages:** Dashboard, AI Chat, Resume Upload, Recommendation Dashboard, Company Explorer,
  Company Comparison, Analytics, Conversation History.
- **UX details that sell it:** streaming chat responses, skeleton loaders, score breakdown
  visualizations (the explainability!), roadmap as a timeline, responsive + keyboard-navigable.

---

## 18. Folder structure

```
placement-intelligence/
├─ backend/
│  ├─ app/
│  │  ├─ api/            # routers, deps
│  │  ├─ schemas/        # pydantic request/response
│  │  ├─ services/       # use-cases (chat, resume, recommend, company, analytics)
│  │  ├─ orchestration/  # langgraph supervisor + subgraphs + state
│  │  ├─ repositories/   # sql only
│  │  ├─ providers/      # llm/, embeddings/, cache/ (interfaces + impls)
│  │  ├─ domain/         # models, scoring, taxonomy logic
│  │  ├─ prompts/        # versioned prompt files
│  │  ├─ core/           # config, logging, exceptions, di
│  │  └─ db/             # session, migrations (additive), pgvector setup
│  ├─ tests/             # unit / repo / api / eval
│  └─ pyproject.toml
├─ frontend/
│  ├─ src/{pages,features,components,lib,hooks,styles}
│  └─ vite.config.ts
├─ eval/                 # golden sets + eval runner + reports
├─ deploy/               # docker-compose, Dockerfiles, .env.example
└─ README.md
```
Every module reusable and independent (per spec): providers, taxonomy, scoring, and repositories
have no framework dependencies and are individually testable.

---

## 19. Deployment architecture

- **Docker Compose** for parity: `api`, `frontend`, `postgres` (pgvector image), `redis`.
- Dev on Windows via Docker Desktop → identical to prod; pgvector avoids Windows-native FAISS pain.
- Embedding model baked into the API image (offline, deterministic).
- Config via `.env`; `.env.example` committed (below); secrets never hardcoded.
- Health/readiness probes; migrations run additively on startup.
- Path to cloud: same compose → ECS/Fisly/Render/Fly; Postgres → managed pgvector-enabled instance.

---

## 20. Performance & scalability

- **Router-first retrieval** keeps the median query LLM-free and sub-10ms.
- **Bounded LLM work:** synthesis over retrieved facts only; re-rank over top-K only.
- **Caching:** recs + hot queries in Redis.
- **Indexes:** GIN (full-text), B-tree (filters), HNSW (vectors).
- **Async I/O** throughout; connection pooling.
- **Scale story:** stateless API → horizontal scale; Postgres read replicas for read-heavy
  analytics; embeddings scale in-DB to ~100k+ rows before needing a dedicated vector service.

---

## 21. Evaluation harness (the differentiator)

**[Design decision — added]** You cannot claim "production recommendation system" without knowing
if it's good. `eval/` contains:
- **Golden query set** — NL queries with expected structured results → measures retrieval routing
  + correctness (exact-match / recall\@k).
- **Golden resume→company set** — hand-labeled "should recommend / eligible" pairs → measures
  ranking (NDCG\@k, precision\@k, eligibility-violation rate = must be 0).
- **Regression gate** — eval runs in CI; a weight/prompt change that drops NDCG or introduces an
  eligibility violation fails the build.
This is what makes a reviewer believe you've shipped ML.

## 22. Observability
- Per-run trace: intent, path taken, retrieval mode, LLM calls, tokens, cost, latency, cache-hit
  (in `agent_run_log`).
- Cost dashboard by intent — proves the "LLM only when needed" claim with numbers.

---

## 23. Technology justification (one line each)

- **PostgreSQL + pgvector** — single source of truth; transactional data+vectors; no sync layer.
- **LangGraph** — typed state, conditional routing, retries, visualizable orchestration.
- **all-MiniLM-L6-v2** — small, local, free, fast; good enough for short skill/role cards.
- **FastAPI + async** — performance + typing + OpenAPI for a typed frontend client.
- **Redis** — genuine caching/session/rate-limit value, not decoration.
- **Grok (abstracted)** — default per spec; swappable; local fallback for PII.
- **React/TS/Vite/Tailwind** — modern, fast, the look you asked for.

## 24. Future extensions
- Trained LTR re-ranker once outcome data exists (§10 upgrade path).
- Auth + multi-tenant (colleges) + role-based access.
- Interview-prep agent grounded in each company's process.
- Peer benchmarking ("students like you got placed at…") once privacy-safe aggregation exists.
- Streaming + tool-calling agents; pgvector → dedicated vector service only if corpus explodes.

---

## 25. Self-critique & iteration

**Weakness 1 — "Multi-agent" is still partly marketing.** Three routed sub-graphs is orchestration,
not emergent multi-agent behavior. *Mitigation:* I frame it honestly as a supervisor graph and let
the *routing + hybrid retrieval + explainable ranking* be the substance. Don't oversell autonomy in
interviews; sell the engineering.

**Weakness 2 — Skill taxonomy is a cold-start burden.** A good taxonomy is real work and a bad one
silently degrades matching. *Mitigation:* seed from the distinct skills already in the dataset +
a public skills list, auto-log unmapped skills, grow it from real data. Ship v1 with dataset-derived
skills only; treat coverage as a tracked metric.

**Weakness 3 — Recommendation quality is unlabeled at launch.** Hand-set weights may be wrong.
*Mitigation:* the golden-set eval (§21) gives a proxy signal now; the LTR path (§10) fixes it once
data exists. Being explicit about this is a strength, not a gap.

**Weakness 4 — LLM re-rank can override good deterministic scores.** *Mitigation:* constrain the
re-rank to reorder within top-K and require it to justify using the provided features; log when it
disagrees with the linear score so you can measure whether it helps (and disable it if eval says no).

**Weakness 5 — Resume PII + free-tier training.** Real risk. *Mitigation:* local provider for resume
structuring, store structured JSON not raw text, hash pointers, and make the training-enabled path
an explicit opt-in — not the silent default.

**Weakness 6 — No auth in v1 with PII present.** *Mitigation:* acceptable for a portfolio v1 if you
scope resumes to per-session IDs, avoid logging raw text, and document auth as the first v2 item.

**Net after iteration:** the design is deterministic-first, single-store, explainable, evaluated,
and honestly framed — which is exactly what distinguishes a production platform from a demo on a
resume. The strongest talking points are: (1) router-based hybrid retrieval that avoids the LLM,
(2) eligibility-gated multi-signal explainable ranking with an LTR upgrade path, (3) the skill
taxonomy that makes matching correct, and (4) an eval harness that proves it.

---

## Appendix — `.env.example`
```
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_NAME=placement_agent
DATABASE_SCHEMA=public
DATABASE_USER=postgres
DATABASE_PASSWORD=4222
DATABASE_URL=postgresql://postgres:4222@localhost:5432/placement_agent

# LLM (read from env; never hardcode)
LLM_PROVIDER=grok
XAI_API_KEY=your_key_here
LLM_MODEL=grok-4.3

# Embeddings
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
EMBEDDING_DIM=384

# Redis
REDIS_URL=redis://localhost:6379/0

# App
APP_ENV=development
LOG_LEVEL=INFO
```
```
> Note: connection strings and passwords in a committed `.env.example` should be placeholders in a
> real repo. Yours are included here because you supplied them explicitly; consider swapping the
> real password for a placeholder before pushing to a public GitHub.
```
