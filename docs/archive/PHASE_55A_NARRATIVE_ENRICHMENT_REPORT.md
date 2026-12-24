# Phase 55A — Narrative Enrichment

**Type:** first runtime *use* of Enterprise Knowledge (feature-flagged, additive) · **Date:** 2026-07-07 · **Status:** complete, flag-OFF byte-identical

Phases 54A–54I built the Business Context, the read-only Narrative Adapter, wired five consumers, activated one adapter per request and unified explainability — but **all of it was traceability only**: it attached metadata, it never changed a word of the narrative. Phase 55A is the **first phase in which Enterprise Knowledge influences runtime output**: the canonical narrative's *wording* is now enriched with authored business semantics — deterministically, additively, and only when the pack has something stronger to say than the generic template.

> Evidence > Governance > Business Context > generic templates. Business Context may **enrich, never replace**, evidence. No LLM, no heuristics, no scores/facts/numbers/verdicts/ordering changed. Flag OFF (default) → byte-identical.

---

## 1. What was built

A new self-contained package **`narrative_enrichment/`** (`enrich.py`, `__init__.py`) plus a three-line wiring into the one narrative-governance builder.

- **`enrich_narrative_authority(auth, adapter, *, metric)`** — the single entry point. It reads the already-computed `NarrativeAuthority` (archetype / headline / decision / confidence are frozen by the time it runs) and enriches only descriptive *wording*.
- **`build_enrichment(metric, adapter)`** — assembles the additive, fully-traced `narrativeEnrichment` block, **scoped to the narrative's primary metric**.
- Duck-typed on the Phase-54B adapter's public interfaces — imports nothing from `enterprise_knowledge`; cannot mutate the context, resolution or any surface.

**Wiring (`executive_narrative/narrative_authority.py`):** one optional additive field `NarrativeAuthority.narrative_enrichment` (omitted from `to_dict()` when `None` → byte-identical), and — after the canonical narrative is fully computed — one guarded call:

```python
if adapter is not None and getattr(adapter, "is_available", False):
    from narrative_enrichment import enrich_narrative_authority
    enrich_narrative_authority(auth, adapter, metric=metric)
```

No EKL / parser / governance-gate / consumer-builder code was touched. The archetype/headline/decision/confidence logic is read-only to this phase.

---

## 2. The enrichment model (why it is safe)

Four rules make this the *first* output-influencing phase without violating any 54-series guarantee:

1. **Scoped to the primary metric.** Enrichment fires **only** when the narrative's primary metric name matches an authored KPI name *exactly* (case-insensitive). It then uses *that one metric's* authored meaning + the decision / rules / relationships keyed directly to it (`source_kpi == kpi.id`, `concept_id == kpi.concept_id`, concept as a relationship endpoint), each capped (≤2 decisions, ≤2 rules, ≤2 relationships) in authored order. When the primary metric is not authored, **nothing is enriched** — safe and honest. This is what keeps it *relevant* rather than a pack dump.
2. **Additive wording only.** It **appends** authored bullets to `rationale` *after* the evidence bullets, and appends **one** definitional clause to `executive_position`. It never edits or removes an evidence sentence, a number, the archetype, the headline, the decision choice, the confidence, or the story order. Those are read, never written.
3. **Definitional, never a data claim.** Only authored *meaning* — what a KPI/rule/relationship **is** — is injected, never a statement about the current dataset's direction or magnitude. So it is structurally impossible to introduce an unsupported claim about the data. Numerical evidence always dominates.
4. **Deterministic.** Authored order, fixed caps, exact matching — no scoring, no fuzzy matching, no heuristics, no LLM, no clock. Two runs are byte-identical (tested).

Every appended fragment is a verbatim authored string behind a fixed source marker (`Business meaning — `, `Business decision — `, `Business rule — `, `Known relationship — `), so it is trivially traceable and the **unsupported-statement count is provably 0** (a benchmark strips the markers/scaffolds and asserts every remaining fragment is a substring of the authored corpus).

---

## 3. Before vs After

### 3.1 Generic enterprise example — CRM, primary metric **Customer Retention**

**Executive position**
- *Before:* “Customer Retention has remained effectively flat for 5 periods. … The strategic task is creating growth, not arresting a decline.”
- *After (appended clause only):* “… not arresting a decline. **In business terms, Customers kept.**”

**Rationale** (evidence bullet unchanged and first; authored bullets appended)
- *Before (1):* `Stasis confidence 0.72 ≥ 0.55: a flat business cannot be a turnaround/risk story. Archetype forced to strategic_stagnation.`
- *After (7):* the evidence bullet, then —
  - `Business meaning — Customer Retention: Customers kept. The dominant driver of lifetime value.`
  - `Business decision — Invest in the segments with the best retained value. (trigger: retention falling in a key segment)`
  - `Business rule — [info] Higher customer retention is better; retaining an existing customer is far cheaper than acquiring a new one and compounds lifetime value.`
  - `Business rule — [warning] Rate measures … must fall within 0-100%; a value outside that band indicates a definition or scaling error.`
  - `Known relationship — customer_satisfaction → customer_retention_rate: Satisfaction is the leading driver of retention.`
  - `Known relationship — net_promoter_score → customer_retention_rate: Advocacy (NPS) leads retention and referral.`

Metrics: business-term markers 0 → 6, rationale bullets 1 → 7, **unsupported = 0**, enriched fields `[rationale, executivePosition]`.

### 3.2 HPCL example — Refinery, primary metric **Gross Refining Margin**

- *Position after:* “… not arresting a decline. **In business terms, Profit made from refining each barrel.**”
- *Rationale after (4):* evidence bullet, then
  - `Business meaning — Gross Refining Margin: Profit made from refining each barrel.`
  - `Known relationship — product_yield → gross_refining_margin: A richer valuable-product yield lifts refining margin.`
  - `Known relationship — specific_energy_consumption → gross_refining_margin: Higher energy intensity raises variable cost and erodes margin.`

Metrics: markers 0 → 3, bullets 1 → 4, **unsupported = 0**.

### 3.3 Other generic enterprise domains (same behaviour, different pack)

| Domain | Metric | Position clause appended | Bullets 1→ | Unsupported |
|---|---|---|---|---|
| CRM | Net Promoter Score | “Willingness to recommend.” | 6 | 0 |
| HR | Attrition Rate | “Employees who leave.” | 7 | 0 |
| Marketing | Campaign ROI | “Return generated by a campaign per unit of cost.” | 6 | 0 |

Each also appends the pack's recommended **executive decision** (with its authored trigger), the metric's **data-quality guardrail rules**, and its key **relationships** — all traceable to `generic/<pack>`.

### 3.4 Unauthored metric — the honest no-op

CRM dataset, primary metric **“Revenue”** (not authored as a CRM KPI): enrichment does **not** fire. Wording is byte-identical to before; only the 54C `businessContext` traceability key is present. This is the guard that prevents attaching a mismatched meaning to a metric the pack does not know.

---

## 4. Benchmark

| Measure | Result |
|---|---|
| **Narrative improvement** | +3 to +6 authored, metric-relevant bullets + 1 definitional position clause per enriched narrative (CRM/refinery/HR/marketing) |
| **Business-terminology usage** | source-marked business-term count 0 → 3–6 per narrative (was 0 authored terms pre-55A) |
| **Unsupported-statement count** | **0** across every domain tested (proven: every fragment is a substring of the authored corpus) |
| **Determinism** | two builds byte-identical (tested); no clock/random/scoring/fuzzy-match |
| **Performance** | enriched build ≈ 0.59 ms vs 0.007 ms base → **+0.58 ms**, incurred **only** under the flag on an authored metric; flag-off cost is one `is_available` branch (≈0) |

---

## 5. Runtime flow

Unchanged from Phase 54H except one additive step inside `build_narrative_authority`:

```
build_narrative_authority(rc, …, adapter=A)         (Studio PACKAGE, Phase 54H)
   ├─ compute archetype / headline / decision / confidence / rationale   (governance — untouched)
   ├─ attach businessContext traceability                                (54C — additive)
   └─ if adapter.is_available:                                           (55A — additive)
         enrich_narrative_authority(auth, A, metric=metric)
             • rationale += authored bullets (scoped to primary metric, evidence stays first)
             • executive_position += one definitional clause (evidence sentence preserved verbatim)
             • auth.narrative_enrichment = {scoped, fully-traced block}
```

The enriched `auth.to_dict()` (now carrying `narrativeEnrichment` and the enriched `rationale`/`executivePosition`) flows through the **unchanged** `executive_narrative/governance.py` onto the dashboard / presentation / memo, so every surface references the one enriched canonical narrative. Governance stays authoritative: the audit keys (archetype, headline, decision.chosen, rootCauseSummary) are exactly what governance computed.

---

## 6. Regression

- **12/12** new `test_narrative_enrichment_55a.py` pass: byte-identical for absent / disabled / low-confidence / **unauthored-metric** adapters; verdict-unchanged + wording-enriched on an authored metric; scoping (only the primary metric's keyed items); **0 unsupported** (real CRM + fake); determinism; evidence-preserving idempotent position clause; benchmark shape.
- **`test_narrative_wiring_54c.py`** reverted to its original assertions and passes — because `_rc()`'s metric “Revenue” is unauthored in CRM, 55A does not fire there, so 54C's byte-identical-except-`businessContext` guarantee still holds exactly.
- **123/123** in the targeted slice — **Narrative (36), adapter (54B), decision/storyplan/dashboard/memo (54D–G), runtime activation (54H), unified explainability (54I), thesis (45), artifact consistency** — all pass (exit 0). Governance's one-narrative / stasis / audit guarantees intact.
- **Full backend regression:** standing baseline held — only the 3 pre-existing, knowledge-unrelated failures (`test_chinook_end_to_end_honest_narrative`, `test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage`). The suite runs flag-off, so every surface is byte-identical; enrichment is inert until `EKL_NARRATIVE_ADAPTER` is enabled **and** the primary metric is authored.

---

## 7. Remaining gaps / future work

1. **Concept-based metric matching.** Enrichment currently fires on an exact metric↔KPI-*name* match. A metric whose column resolves to the KPI's concept but is labelled differently (e.g., a “Revenue” column mapping to an authored revenue KPI) is not yet enriched. Matching on the resolved concept id (already in the Business Context) would widen coverage without loosening determinism — the natural 55B.
2. **Surface rendering.** The enriched `rationale` / `narrativeEnrichment` reach every surface's `narrativeAuthority` block, but the frontend renderers do not yet surface them as visible prose. A renderer pass (behind the same flag) would make the improvement visible to an executive, not just present in the governed object.
3. **Decision-reason enrichment.** The canonical decision's `reason` wording is left untouched this phase (verdict-adjacent). Enriching it from the matching authored decision — additively and behind the flag — is a candidate once surface rendering exists.
4. **Staged rollout.** `EKL_NARRATIVE_ADAPTER` stays OFF in production. Enabling it should ship with a byte-diff capture (only `rationale` growth, the appended position clause, `businessContext` and `narrativeEnrichment` may appear) before defaulting on.

---

## 8. Success criteria — met

- ✅ Business Context measurably improves narrative quality (authored, metric-relevant meaning + decision + rules + relationships added across CRM / refinery / HR / marketing).
- ✅ No unsupported statements (0 in every domain; definitional-only, verbatim-traceable).
- ✅ No governance regressions (verdict keys unchanged; governance stamping/audit untouched).
- ✅ Deterministic output preserved (byte-identical across runs; flag-OFF byte-identical).
- ✅ Evidence > Governance > Business Context > generic templates enforced (evidence bullets stay first; enrichment appends, never replaces; unauthored metric → no-op).

Stopped after successful implementation, as instructed.
