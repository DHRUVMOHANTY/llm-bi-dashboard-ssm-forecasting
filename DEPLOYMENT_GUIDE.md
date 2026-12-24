# Deployment Guide

## Two compose files, two purposes

| | `docker-compose.yml` | `docker-compose.prod.yml` |
|---|---|---|
| Purpose | Local development (unchanged by Phase A, beyond healthchecks) | Immutable production deployment |
| Backend/frontend code | Bind-mounted from host (`./services/backend:/app`) | Baked into the built image, no host mount |
| Backend command | `uvicorn ... --reload` | `uvicorn ... --workers 4` (no `--reload`) |
| Frontend command | `npm run dev` | `npm run build && npm run start` |
| Hot reload | Yes (polling-based, for Windows bind-mount compatibility) | No — there is nothing to reload, code is in the image |
| Use when | Actively editing code | Deploying a reviewed, built artifact |

**Nothing about the development workflow changed.** `docker compose up` still does exactly what it
did before this mission — bind-mounts, hot reload, `--reload`/`npm run dev`. The only change to
`docker-compose.yml` itself is Task 2's healthchecks (`docs/archive/PHASEA_IMPLEMENTATION.md`),
which don't affect how the containers run, only how their status is reported. Nothing completed in
the 2026-07-22 session (KPI Picker fix, forecast fallback, documentation cleanup) touched
deployment configuration — this guide is otherwise unchanged.

## Running production

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

This builds fresh images from each service's `Dockerfile` (same Dockerfiles the dev file uses —
Task 3 didn't need to change any of them, since the dev-vs-prod difference is entirely in which
`volumes:`/`command:` the compose file specifies, not in how the image itself is built) and starts
every container with no source bind mount. `postgres_data`, `redis_data`, `uploads_data`, and
`model_cache` remain named Docker volumes (persisted data, correctly NOT removed — only *source
code* bind mounts were removed).

**Updating a production deployment** means building a new image and redeploying it —
`docker compose -f docker-compose.prod.yml up -d --build` again, or your orchestrator's equivalent
rolling-update mechanism. There is no "edit a file and it just updates" path in this file, by
design — that is the entire point of the immutability requirement Task 3 was asked to satisfy.

## Health checks (Task 2, apply to both files)

| Service | Check | Grace period |
|---|---|---|
| `postgres` | `pg_isready` | — (unchanged) |
| `redis` | `redis-cli ping` | — (unchanged) |
| `backend` | `curl -f http://localhost:8000/health` | 20s |
| `frontend` | `wget --spider http://localhost:3000/` | 30s (60s in prod — production build takes longer to become ready) |
| `transformer` | `curl -f http://localhost:8001/health` | 120s (GPU model load) |
| `forecasting` | `curl -f http://localhost:8002/health` | 120s (CUDA kernel warm-up) |

`backend` and `frontend` in `docker-compose.prod.yml` both wait for their `depends_on` health
condition before starting, same as the dev file — `frontend` won't start serving until `backend`
reports healthy, and `backend` won't start until `postgres`/`redis` do.

## What this deployment configuration does not yet cover

Documented plainly, not silently — these were out of Task 3's explicit scope ("Do not change
development workflow" and the mission's overall "operational hardening, not a feature build"
framing):

- **No CI/CD deploy step** that actually runs `docker compose -f docker-compose.prod.yml up`
  against a real target host — `.github/workflows/ci.yml` (Task 4) validates code correctness, it
  does not deploy. Wiring a deploy step is a distinct, separately-scoped piece of work.
- **No secrets management beyond `.env`** — `docker-compose.prod.yml` reads the same `.env` file
  the dev file does (`env_file: .env`), which is appropriate for `.env`'s existing role in this
  project but is not a hardened secrets story (a vault, or your cloud provider's native secrets
  manager, would be the next step for a real production credential).
- **No horizontal scaling / orchestrator manifests** (Kubernetes, ECS, ...) — this is a
  single-host Compose deployment, matching the project's current scale and the mission's own
  scope. `docs/archive/PRODUCTION_READINESS.md`'s "no application-level healthchecks... no CI/CD"
  finding is now two-thirds addressed (healthchecks: done; CI: done, deploy-step: not done); a
  genuine multi-host production rollout is a larger, separately-scoped effort than this mission.
