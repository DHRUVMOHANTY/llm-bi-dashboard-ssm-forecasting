# Storage Architecture

## Purpose

The storage architecture is optimized for:

* speed
* scalability
* low storage cost
* fast inference
* schema-first persistence

The platform stores semantic structures instead of rendered outputs.

---

# Core Principle

## Schema-First Persistence

Store:

* DashboardSchema JSON
* PresentationSchema JSON
* semantic metadata
* forecasting outputs

Do NOT store:

* rendered HTML
* screenshots
* full DOM snapshots
* duplicate visual assets

---

# Dataset Storage

## Raw Datasets

Store:

* compressed CSV
* parquet format
* dataset metadata

Avoid:

* duplicate uploads
* unnecessary copies

---

# Forecast Storage

## Forecast Cache

Store:

* forecast outputs
* confidence intervals
* model metadata

Cache Key:
dataset + metric + horizon

Use:

* Redis cache
* async invalidation

Avoid:

* retraining identical forecasts

---

# Transformer Output Storage

Store:

* generated schemas
* prompt metadata
* generation timestamps

Avoid:

* storing intermediate tokens
* storing verbose transformer logs

---

# Export Storage

Generate:

* PPTX on-demand
* PDF on-demand

Avoid:

* permanent rendered export storage

Temporary exports:

* auto-expire
* background cleanup

---

# Frontend Optimization

Use:

* React Query caching
* lazy widget loading
* dynamic imports
* virtualized rendering

Avoid:

* giant initial bundles
* eager chart rendering

---

# Backend Optimization

Use:

* async FastAPI routes
* background jobs
* batched forecasting
* Redis task queues

---

# Scalability Strategy

Future support:

* object storage
* CDN assets
* distributed inference
* multi-tenant caching
* vector databases

---

# Performance Principles

Optimize for:

* low latency
* small payloads
* reusable schemas
* incremental rendering
* inference efficiency

The renderer should remain:

* lightweight
* schema-driven
* frontend-native
