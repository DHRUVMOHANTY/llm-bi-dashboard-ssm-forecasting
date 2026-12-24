# Document Index

Master index of every document in this repository. Start with **New engineer? Start here**
below if you're onboarding; otherwise use this page to find anything without searching manually.

---

## New engineer? Start here

| Document | What it's for |
|---|---|
| **[NEW_ENGINEER.md](NEW_ENGINEER.md)** | The one file to read first — what/how/where/what-to-avoid, one working day to productive |
| **[SYSTEM_MAP.pdf](SYSTEM_MAP.pdf)** | One-page architecture poster — print it |

---

## HANDOVER/ — the engineering handover package (Phase 64A)

| # | Document | Covers |
|---|---|---|
| 01 | [HANDOVER/01_EXECUTIVE_OVERVIEW.pdf](HANDOVER/01_EXECUTIVE_OVERVIEW.pdf) | Purpose, business value, capabilities, tech stack, live screenshots |
| 02 | [HANDOVER/02_SYSTEM_ARCHITECTURE.pdf](HANDOVER/02_SYSTEM_ARCHITECTURE.pdf) | Services, reasoning pipeline, Studio orchestrator sequence, data flow, EKL overlay, frontend layout |
| 03 | [HANDOVER/03_DEVELOPER_GUIDE.pdf](HANDOVER/03_DEVELOPER_GUIDE.pdf) | Repo layout, coding conventions, entry points, how to debug, test baseline |
| 04 | [HANDOVER/04_RUNTIME_FLOW.pdf](HANDOVER/04_RUNTIME_FLOW.pdf) | One request end to end — upload through to dashboard/deck/memo, stage by stage |
| 05 | [HANDOVER/05_ENTERPRISE_KNOWLEDGE_GUIDE.pdf](HANDOVER/05_ENTERPRISE_KNOWLEDGE_GUIDE.pdf) | Knowledge packs, resolution, Business Context, Explainability, how to add a pack, validation pipeline |
| 06 | [HANDOVER/06_COMPONENT_REFERENCE.pdf](HANDOVER/06_COMPONENT_REFERENCE.pdf) | Per-subsystem reference: purpose / inputs / outputs / dependencies / files / extension points |
| 07 | [HANDOVER/07_DEPLOYMENT_GUIDE.pdf](HANDOVER/07_DEPLOYMENT_GUIDE.pdf) | Docker, env vars, ports, volumes, restart/recovery, updating packs, production gaps |
| 08 | [HANDOVER/08_PHASE_HISTORY.pdf](HANDOVER/08_PHASE_HISTORY.pdf) | Every phase, grouped into 9 milestones — the summarized "how we got here" |
| 09 | [HANDOVER/09_TROUBLESHOOTING.pdf](HANDOVER/09_TROUBLESHOOTING.pdf) | Real problems previously hit, with symptom/cause/fix, logs, recovery |
| 10 | [HANDOVER/10_FUTURE_ROADMAP.pdf](HANDOVER/10_FUTURE_ROADMAP.pdf) | Remaining work, prioritized (P0/P1/P2), grounded in existing deferred-work lists |

---

## Root-level reference documents (current, authoritative)

| Document | What it's for |
|---|---|
| **[PROJECT_HANDOVER.md](PROJECT_HANDOVER.md)** | **The master handover document** — chronological work log, open items, repository status, and next priorities. Read this second, after `NEW_ENGINEER.md`. |
| [SYSTEM_ARCHITECTURE_V2.md](SYSTEM_ARCHITECTURE_V2.md) | Authoritative architecture baseline as of end of Phase 54I — flags, extension points, rollout strategy |
| [PROJECT_STATUS.md](PROJECT_STATUS.md) | Detailed runtime/service-level status snapshot (last reviewed 2026-07-01 — see `SYSTEM_ARCHITECTURE_V2.md` and `PROJECT_HANDOVER.md` for anything since) |
| [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) | Docker/env/port/volume reference for standing the platform up |
| [CI_CONFIGURATION.md](CI_CONFIGURATION.md) | What `.github/workflows/ci.yml` runs and how the regression gate works |
| [KNOWN_ISSUES.md](KNOWN_ISSUES.md) | Every currently-open defect, with severity/impact/workaround |
| [ROLLBACK_PLAN.md](ROLLBACK_PLAN.md) | How to revert the evidence-sourced business-importance kill switch, if ever needed |
| [VERSION.md](VERSION.md) | Current platform version tag and regression status |
| [CHANGELOG_v1.0.0.md](CHANGELOG_v1.0.0.md) | Itemized delta that produced the v1.0.0 tag |
| [schemas/architecture.md](schemas/architecture.md) | **Historical only** — the original day-1 vision spec (mentions Celery/S3/Kubernetes/Qwen — none shipped). Read `SYSTEM_ARCHITECTURE_V2.md` for current fact. |
| [docker-compose.yml](docker-compose.yml) | The 6-service runtime definition |
| [.env.example](.env.example) | Environment variable template |

---

## docs/archive/ — historical phase, sprint, RFC & authoring reports (preserved, not summarized)

**197 documents**, fully indexed in **[docs/archive/INDEX.md](docs/archive/INDEX.md)** — filename,
description, and historical purpose for every one, grouped by initiative (Phase 51 through the
2026-07-22 documentation cleanup). Read the archive only when you need the complete record behind
one specific past decision; `HANDOVER/08_PHASE_HISTORY.pdf` and `PROJECT_HANDOVER.md` are the
summarized versions most people need.

*(Phases 4–50 predate standalone report files on disk — their history is summarized in
`HANDOVER/08_PHASE_HISTORY.pdf` §1–§6, sourced from `SYSTEM_ARCHITECTURE_V2.md` and
`PROJECT_STATUS.md`.)*

---

## How this index stays useful

When a new phase/sprint/RFC report is written, archive it under `docs/archive/` immediately and
add one row to the relevant group in `docs/archive/INDEX.md` (or a new group, if it starts a new
milestone) — don't let either index drift out of sync with what's actually on disk. As of
2026-07-22, every completed report at the repository root (149 files) was swept into the archive
in one pass for exactly this reason — don't let it build up again.
