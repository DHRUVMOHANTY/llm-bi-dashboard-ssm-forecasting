# New Engineer Onboarding

Welcome. This is the one file you should read start to finish before touching code. It answers
the questions you actually have on day one; everything else is one click away in `HANDOVER/`.

Budget: this file + a `docker compose up` + a skim of `HANDOVER/02_SYSTEM_ARCHITECTURE.pdf` and
`HANDOVER/04_RUNTIME_FLOW.pdf` should get you productive inside one working day.

---

## What is this project?

An AI-native business-intelligence platform, built for HPCL. You give it a dataset (CSV, Excel,
JSON, or a live database connection) and it produces three **governed** executive artifacts from
one shared analysis:

- a **dashboard** (KPIs, charts, a leadership decision panel),
- a **slide deck** (a themed, story-arc-ordered presentation), and
- a **memo** (a six-section written board memo).

Plus built-in forecasting (Mamba state-space model) and a conversational "Studio" for refining any
surface in plain language. The platform also carries real HPCL business vocabulary — 11
business-unit knowledge packs (refinery, retail, pipeline, LPG, aviation, finance, and more) — so
the language it produces reads like an analyst who knows the business.

**The one thing to internalize before writing any code:** the LLM in this system is a
*copywriter*, never an accountant. Every number is computed by deterministic Python; the language
model is only ever allowed to reword prose that already passed governance. If you're ever asked to
add a feature that needs a number, compute it in Python — never in a prompt.

Full picture: `HANDOVER/01_EXECUTIVE_OVERVIEW.pdf`.

---

## What's the current state? (read this before anything else)

**v1.0.0, Release Candidate.** Architecture is frozen and documented in `SYSTEM_ARCHITECTURE_V2.md`;
the Executive QA Engine and regression gate both pass at a healthy baseline. There is no
authentication layer on any API route yet — see "How do I deploy?" below.

**Current priorities**, in order — full detail and rationale for each is in
`PROJECT_HANDOVER.md` §"Recommended Next Priorities":
1. Story Thesis canonicalization (re-source it from the Canonical Decision Package)
2. Governance policy RFC (quarantine-contagion scope — needs a product decision, not just code)
3. Forecast transparency (the UI always labels a forecast "Mamba SSM" even when a fallback ran)
4. Analytics Quality Sprint 2 (continuing the semantic-integrity work from Sprint 1)

**Current known limitations** (full list, with severity/workaround: `KNOWN_ISSUES.md`):
headline selection has no EKL preference outside near-ties on a few named domains; the one-shot
`/api/generate/presentation` path doesn't get the newer intelligence stack (use the Studio
`/api/studio*` flow instead); forecast model labeling is misleading on short-series fallbacks;
Story Thesis sourcing and governance quarantine scope are open architectural/policy questions.

None of the above are correctness bugs in what ships today — they're scoped, documented gaps for
whoever picks this up next.

---

## How do I run it?

```bash
cp .env.example .env
# edit .env — set a real POSTGRES_PASSWORD before anything beyond local dev

docker compose up -d --build
docker compose ps        # all 6 services should be healthy
```

Then open `http://localhost:3000`. Upload a CSV from the Datasets page, or use one of the sample
datasets already loaded. Full detail (ports, env vars, volumes, restart/recovery): `HANDOVER/07_DEPLOYMENT_GUIDE.pdf`.

Requires Docker + Docker Compose, and — for GPU-accelerated forecasting/LLM copywriting — an
NVIDIA GPU with CUDA. Both GPU services degrade gracefully (deterministic fallback) without one.

---

## Where do I start?

1. **This file**, start to finish.
2. **`PROJECT_HANDOVER.md`** — the chronological work log, open items, and current priorities. Read this second, before touching code.
3. **`HANDOVER/01_EXECUTIVE_OVERVIEW.pdf`** — five minutes, what/why/screenshots.
4. **`HANDOVER/02_SYSTEM_ARCHITECTURE.pdf`** — how the six services and the reasoning pipeline fit together.
5. **`HANDOVER/04_RUNTIME_FLOW.pdf`** — walk one request end to end, stage by stage.
6. **`HANDOVER/03_DEVELOPER_GUIDE.pdf`** — repo layout, conventions, entry points, how to debug.
7. Pick the subsystem you're actually working on in **`HANDOVER/06_COMPONENT_REFERENCE.pdf`**.

`SYSTEM_MAP.pdf` (repo root) is a one-page poster version of all of the above — print it.

---

## How is it structured?

```
services/
├── backend/     FastAPI, ~90 Python packages, ~1,497 tests   (all BI reasoning lives here)
├── frontend/    Next.js 14 — schema-driven, logic-free renderers only
├── transformer/ flan-t5 — LLM copywriter, never computes a number
└── forecasting/ PyTorch + Mamba SSM — time-series forecasting
```

Backend flow: **Ingest → Semantic model → Analysis → Narrative → Governance → Artifacts.**
Frontend renders whatever JSON schema the backend hands it and makes zero business decisions.
Full detail: `HANDOVER/02_SYSTEM_ARCHITECTURE.pdf`, `HANDOVER/03_DEVELOPER_GUIDE.pdf`.

---

## What should I avoid changing?

- **Never let a number, ranking, or forecast originate from an LLM call.** Compute it in Python;
  hand the LLM only already-governed text to reword.
- **Never bypass the governance gate** (`governance_gate/`) for "just this one surface" — it's the
  single fail-closed enforcement layer for a reason.
- **Never make a frontend component decide whether a claim is true or invent a fallback fact** —
  that decision belongs in the backend schema. Renderers stay logic-free.
- **Never author a knowledge pack against a peer pack** — inherit from `core/` modules only, or
  you break the Compatibility Bridge that keeps concept roles closed.
- **Audit before you build.** Grep for an existing engine before adding a new one — several past
  phases turned out to be "wire up data that was already computed" rather than new analytics. See
  `HANDOVER/08_PHASE_HISTORY.pdf` §9 for the pattern.
- **Don't treat `schemas/architecture.md` as current fact** — it's the original day-1 vision doc
  (mentions Celery, S3, Kubernetes, Qwen/Llama/Mistral) and none of that reflects what shipped.
  `SYSTEM_ARCHITECTURE_V2.md` and this handover package are accurate; that file is historical.

---

## How do I add a knowledge pack?

No code change required — packs are pure JSON.

```bash
# 1. Create services/backend/knowledge/organizations/<org>/<pack_name>/
#    with ontology.json, kpis.json, dimensions.json, relationships.json,
#    business_rules.json, synonyms.json, glossary.json, narratives.json, _meta.json

# 2. Inherit ONLY from core/ modules — never a peer pack

# 3. Validate — must be 0 errors / 0 warnings
docker exec aibi_backend python -m enterprise_knowledge.validator <org>/<pack_name>

# 4. Restart so the in-memory pack registry reloads
docker restart aibi_backend

# 5. Benchmark cross-domain isolation before calling it done
```

Full detail, including the resolution/confidence mechanics: `HANDOVER/05_ENTERPRISE_KNOWLEDGE_GUIDE.pdf`.

---

## How do I debug?

```bash
docker logs aibi_backend --tail 100 -f
docker exec aibi_backend python -m pytest tests/<file>.py -q      # single test file, live code
docker exec -it aibi_backend python                               # REPL into the running process
docker exec aibi_frontend sh -lc "npx tsc --noEmit"                # type-check
docker exec aibi_frontend sh -lc "npx vitest run"                  # frontend unit tests
```

**The #1 debugging trap:** `api/presentations.py`, `api/dashboard.py`, `api/memos.py` each cache
served schemas in an in-memory registry, loaded from disk once at startup. If a fetched schema
doesn't reflect a code change you just made, don't assume your code is wrong — check whether
you're looking at a stale cached artifact first. Full troubleshooting playbook, with every issue
previously hit and how it was resolved: `HANDOVER/09_TROUBLESHOOTING.pdf`.

---

## How do I deploy?

Local/on-prem via `docker compose up -d --build` (see "How do I run it?" above). For anything
beyond local dev, read `HANDOVER/07_DEPLOYMENT_GUIDE.pdf` §7 first — there is **no authentication
layer** on any API route yet, and several other production-readiness gaps are listed there and in
`HANDOVER/10_FUTURE_ROADMAP.pdf`.

---

## Everything else

`DOCUMENT_INDEX.md` (repo root) is the master index of every document in this handover package —
use it instead of searching manually. Historical phase-by-phase, sprint, and RFC reports (the
detailed "how we got here" record, 197 documents as of the 2026-07-22 documentation cleanup) are
preserved at `docs/archive/`, fully indexed in `docs/archive/INDEX.md` — read them only when you
need the full history behind a specific past decision; `HANDOVER/08_PHASE_HISTORY.pdf` and
`PROJECT_HANDOVER.md` are the summarized versions most people actually need.
