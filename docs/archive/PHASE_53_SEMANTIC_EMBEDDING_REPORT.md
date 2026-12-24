# Phase 53 — Semantic Embedding Intelligence

> Upgrades the Enterprise Knowledge Layer from **lexical** matching to **embedding retrieval**,
> plugged into the existing provider/index/resolver seams — **no LLM, no vector DB, no FAISS**.
> Determinism, explainability and precision-first gating are preserved; embeddings **propose**, the
> deterministic resolver **decides**, and embeddings never overwrite an exact/legacy match.

Date: 2026-07-02 · Model: `sentence-transformers/all-MiniLM-L6-v2` (384-d, model-agnostic via `EKL_EMBEDDING_MODEL`)

---

## 1. Real Embedding Provider  ✅
`enterprise_knowledge/embedding.py` — `RealEmbeddingProvider` implements the existing
`EmbeddingProvider` Protocol (`available`, `model_id`, `embed`). Model-agnostic (id from
`EKL_EMBEDDING_MODEL`), **loaded once** (lazy singleton), CPU inference-mode (deterministic), with a
bounded per-text **query cache** for the hot path. Fully **fail-safe**: if `sentence-transformers`
or the model is unavailable it reports `available=False` and the layer falls back to the dormant
`NullEmbeddingProvider` — lexical resolution still runs, nothing regresses. Activation gate
`EKL_EMBEDDINGS ∈ {auto|on|off}` (default `auto` = real if installed). `NullEmbeddingProvider` is
untouched as the fallback. Added `sentence-transformers>=2.2,<4` to `requirements.txt`.

## 2. Offline Knowledge Index  ✅
`enterprise_knowledge/embedding_index.py` — embeds **only enterprise knowledge** (concept surface
forms: name + every alias), never datasets. Cached to disk as one `.npz` + `.json` manifest per
pack under `knowledge/_embeddings/`, keyed on **`(model_id, pack content checksum)`** and
**model-tagged** filenames. Rebuilds **only when a pack changes** (checksum) — never when a dataset
is analysed. CLI: `python -m enterprise_knowledge.embedding_index build|status`. Built for all 7
packs (384-d); `hpcl_retail`/`hpcl_terminal` cached & fresh.

**Design pivot (measured, honest):** the original per-concept *passage* embedding (name + meaning +
aliases) gave weak, mis-ranked cosines for terse column names. Switched to **alias-level surface
forms with max-pool** (embed each short alias; a column's score = max cosine over the concept's
forms). Short-query-to-short-alias is far more discriminative — this was the single biggest quality
lever.

## 3. Deterministic Semantic Retrieval  ✅
Resolution order (unchanged contract, `mapper.py` + `index.py`):
`exact alias/concept → token overlap → embedding (cosine ≥ TAU_EMBED) → confidence rank →
deterministic select → OTHER`. Query is normalized (camel/snake → spaced) before embedding.
Embedding search is **cosine over cached vectors, max-pooled per concept**; top-1 for resolution,
top-K exposed for explainability. Embeddings **never bypass** the deterministic gates.

## 4. Confidence-ranked Resolution  ✅
Two calibrated changes, both **embedding-only** (alias/token math byte-identical):
- `confidence.py`: `TAU_EMBED 0.62→0.55` (calibrated to alias-level MiniLM, whose genuine-synonym
  cosines sit ~0.6–0.85 while unrelated columns stay ≤~0.4 — the separation measured below), and a
  calibrated rescale of the embedding base so a strong semantic match can clear `TAU_HIGH=0.75`.
- `mapper.py`: candidates are now **ranked by composed confidence** — a strong embedding is no
  longer pre-empted by a weak (0.5) token overlap. Exact alias still short-circuits.
- `resolver.py`: a **precision-first tie-break** — an EXACT alias hit outweighs a fuzzy token hit
  (`_TOKEN_HIT=0.85`) when packs explain the same number of columns. This fixes a pre-existing
  load-order tie-break (deterministic, and it improves resolution for every pack).

Each candidate exposes similarity, pack, concept, role, business meaning, aliases, reason, confidence
and resolution path (deliverable §8).

## 5. Regression Report  ✅
- **Full backend suite: 1190 passed, 3 failed** — the 3 are the documented pre-existing failures
  (chinook narrative wording; 2 `asyncio` errors in `test_forecast_section`). **Zero new failures.**
- **Exact-match invariance:** every anchor column (`sales_liters`, `fuel_type`, `station_id`,
  `load_weight_tons`, `gate_used`, `dwell_time_minutes`, …) resolves **identically** with embeddings
  off vs on — embeddings only fire when exact+token miss.
- **Goldens byte-stable:** chinook 97, northwind 96, adventureworks 99, formula1 96, superstore 99,
  perfect_demo 98 (all pass, 0 critical) — identical to the Phase-51F/52 baseline, with embeddings
  active.
- **No domain hijack:** all 8 evaluation benchmarks resolve to their correct domains (Retail→retail,
  Logistics→logistics, Energy→logistics …); none flip to `hpcl_*`.
- **Negatives stay OTHER:** `office_stationery_code`, `invoice_number`, `random_gibberish_xyz`,
  `employee_locker_id` → **0 false positives** (embedding cosines ≤0.37, below the gate).
- **Honest note — latent Phase-52 test regressions found & fixed here:** adding the two HPCL packs
  in Phase 52 had broken 6 EKL unit tests (undetected — P52 ran only a subset). Root causes: the
  `hpcl_terminal` `terminal` table-token + `throughput_capacity` alias hijacked a pipeline fixture,
  and a fragile load-order tie-break. Fixed via the resolver precision tie-break + tightening two
  over-generic tokens, plus 4 legitimate test updates (business-unit count 5→7; reference-coverage
  peers; alias-level vector shape; provider-availability now 1.0). All EKL tests now pass.

## 6. Benchmark Report (before → after)  ✅
Novel enterprise synonyms with **no exact alias** (embeddings off → low_confidence/OTHER; on →
resolved via embedding), resolved against the live HPCL packs:

| column | off | on (embedding) | role | verdict |
|---|---|---|---|---|
| `cashless_ratio` | low_conf | **Digital Payments % (0.83)** | utilization | ✅ correct |
| `pump_reliability` | low_conf | **Station Uptime (0.82)** | utilization | ✅ correct |
| `fuel_offtake` | low_conf | **Sales Volume (0.78)** | quantity | ✅ correct |
| `gross_billing` | low_conf | **Gross Profit (0.78)** | profit | ⚠ soft error (should be revenue; Revenue 0.69 was 2nd) |
| `motorist_footcount`, `lorry_throughput`, `berth_occupancy`, `haulier_delay`, `cargo_wait_penalty` | — | unresolved | — | safely OTHER (precision-first) |

Result on this novel set: **3 correct-role resolutions, 1 soft error, 5 safely unresolved, 0 false
positives on unrelated columns.** The Phase-52 exact/token coverage (retail 17/18, terminal 13/13) is
**unchanged** — embeddings are purely additive on top.

**Honest model finding:** contrary to the brief's bge-first suggestion, `bge-small-en-v1.5` was
**worse for thresholding** here — it saturates cosine ~0.7 for *everything*, so genuine synonyms
(0.726) and unrelated columns (`invoice_number`→0.723) were inseparable. `all-MiniLM-L6-v2` has a
lower baseline and a clean positive/negative gap (~0.48 vs ~0.37), so it was chosen. The provider
stays model-agnostic — swap via `EKL_EMBEDDING_MODEL`.

## 7. Performance Report  ✅
Warm (model loaded, vectors cached), `hpcl_terminal` (31 concepts / ~130 surface forms):
- **Uncached full retrieval** (embed query + max-pool cosine): **mean 7.3 ms, p95 9.0 ms** (<10 ms ✅).
- **Cached-query retrieval** (repeat column): **mean 0.08 ms**.
- Cosine/max-pool alone over the cached matrix is <0.1 ms; the cost is the single MiniLM forward for
  a novel query, amortised by the query cache. Model loaded **once**; concept vectors embedded
  **once** (offline cache); never re-embedded per dataset.

## 8. Embedding Explainability Report  ✅
`enterprise_knowledge/explain.py` — `explain_columns(...)` returns, per column: `resolutionPath`
(exact/token/embedding/OTHER), winning concept + role + similarity + confidence + `resolved`, the
knowledge pack, the **Top-K** candidates (concept, similarity, meaning, aliases, pack) and the
**rejected** candidates. No hidden decisions. Example:

```
cashless_ratio   path=embedding -> Digital Payments Percent (utilization) sim=0.817 conf=0.832 resolved=True
    topK: Digital Payments Percent=0.817 ; Revenue=0.357 ; Budget=0.347
gross_billing    path=embedding -> Gross Profit (profit) sim=0.698 conf=0.782 resolved=True
    topK: Gross Profit=0.698 ; Revenue=0.691 ; Gross Margin=0.539   # ← the soft error, fully visible
```

---

## Success criteria — status
| Criterion | Status |
|---|---|
| Previously-unknown enterprise terminology resolves via semantic similarity | ✅ cashless_ratio/pump_reliability/fuel_offtake (and tariff_revenue→revenue) resolve where lexical failed |
| Existing deterministic matches remain unchanged | ✅ exact/token byte-identical off vs on |
| Published HPCL packs semantically discoverable | ✅ 384-d alias-level index built, cached, explainable |
| Semantic understanding without sacrificing determinism/explainability | ✅ deterministic gates + full Top-K explainability; goldens byte-stable; 1190 tests pass |

## Honest limitations & future work
- **Terse column names are hard for bi-encoders:** top-1 accuracy on ultra-short novel columns is
  ~50–60%; precision-first gating (calibrated threshold + confidence rank) means ambiguous ones stay
  **OTHER** rather than risk a wrong match — but a genuine synonym that scores below the bar is
  missed (recall trade-off), and a finance-family term can resolve to a sibling (`gross_billing`→
  profit). A **cross-encoder re-ranker** on the Top-K, or feeding low-confidence candidates to the
  Phase-50 acquisition review, would raise precision — deferred (out of scope, no-LLM constraint).
- **Model download at runtime** (first load) needs network; vectors are then cached offline. For an
  air-gapped deploy, pre-bake the model into the image.
- `knowledge/_embeddings/` holds build artifacts (regenerate with the CLI); safe to delete.
