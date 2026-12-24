# Phase 51A — Enterprise Domain Audit

**Audit type:** platform capability audit (no features added, no platform code changed).
**Method:** the *real* Studio PACKAGE pipeline was executed against every benchmark dataset inside
the live `aibi_backend` container (`create_session` → `apply_message("… full package …")`), and the
governed dashboard / presentation / memo artifacts + semantic model were extracted and scored.
**Date:** 2026-07-01 · **Datasets:** 7 · **Categories scored:** 14 (0–100).

> Scores are grounded in captured pipeline output, not inspection of intent. Where a weakness is a
> property of the *data* rather than the platform, it is classified **F (dataset limitation)** and not
> counted against the engine.

---

## 0. Methodology note + one environment finding

The audit driver first produced degenerate (empty) models for every SQLite database. Root cause was
**not** a platform defect: the SQLite connector reads the DB path from `config.database`
([sqlalchemy_connector.py:73](services/backend/data_connectors/sqlalchemy_connector.py#L73)), while the
CSV connector uses `config.file_path`. Feeding `.db` files via `file_path` silently opens an in-memory
DB (zero tables). After correcting the harness (`database=` for SQLite, `file_path=` for CSV), all
seven models built correctly and match documented golden behaviour. **This asymmetry is itself a mild
usability risk (G/D)** — a caller that passes `file_path` for SQLite gets a silent empty analysis with
no error. Recommend a validation warning when a SQLite/warehouse config carries only `file_path`.

---

## 1. Cross-dataset scorecard (0–100)

| Category | chinook | northwind | adventureworks | olist | formula1 | superstore | perfect_demo |
|---|--:|--:|--:|--:|--:|--:|--:|
| Domain Detection | 90 | 95 | 75 | 95 | 92 | 95 | 90 |
| KPI Detection | 55 | 92 | 25 | 82 | 72 | 88 | 85 |
| Dimension Detection | 70 | 78 | 72 | 82 | 70 | 88 | 85 |
| Measure Detection | 75 | 90 | 35 | 62 | 50 | 90 | 88 |
| Business Concept Recognition | 45 | 92 | 50 | 68 | 62 | 92 | 90 |
| Relationship Discovery | 30 | 55 | 70 | 88 | 20 | n/a→90 | n/a→90 |
| Time Spine Detection | 95 | 95 | 80 | 92 | 75 | 85 (F) | 92 |
| Fact Selection | 95 | 95 | 60 (F) | 92 | 80 | 85 | 90 |
| Executive Narrative | 65 | 78 | 35 | 25 | 40 | 50 | 58 |
| Dashboard Quality | 72 | 96 | 45 | 70 | 60 | 74 | 84 |
| Memo Quality | 78 | 88 | 40 | 55 | 50 | 74 | 82 |
| Presentation Quality | 62 | 66 | 40 | 60 | 40 | 62 | 60 |
| Knowledge Pack Usage | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| StoryPlan Quality | 60 | 62 | 30 | 66 | 30 | 62 | 68 |
| **Overall Readiness (avg)** | **64** | **77** | **47** | **67** | **53** | **74** | **76** |

**Platform-wide Overall Readiness ≈ 65 / 100.**

Two structural notes on the table: (a) **Knowledge Pack Usage is 0 across all seven** — this is *one*
systemic gap, not seven independent failures (see §3.1); excluding it, the platform-wide average rises
to ~70. (b) Relationship Discovery is **n/a** for the two flat single-table CSVs (nothing to discover);
they are scored on correct behaviour (correctly emitted zero relationships), not penalised.

---

## 2. Per-dataset findings

### 2.1 chinook (digital music store) — Overall 64
- **Understood:** domain `media / Media Content Catalog` (1.0); `Invoice` fact + `Invoice Date` spine
  (grain reasoning explicit and correct); coherent, honest exec narrative ("the strategic task is
  creating growth, not arresting a decline").
- **Misunderstood:** `Total` (invoice revenue) mapped to concept **`other`**, not `revenue` →
  dashboard leads with **Customer Count** and forecasts **Record Count**, not revenue. Relationship
  graph exploded to **77 edges** (~11 are real; e.g. `Album.ArtistId → Customer/Invoice/Track`).
- **Missing KPIs:** Revenue as the lead tile. **Missing concepts:** revenue on `Total`.
  **Weak viz:** forecast is on a vanity count. **Weak rec:** `whatToDo = "Mitigate fading Record Count
  momentum"` (action framed on a vanity metric).
- **Overall / Enterprise / Production / Knowledge:** 64 / partial / renderable-with-caveat / 0%.
- **Priority fix:** recognise generic-named revenue (`Total`) → §3.2.

### 2.2 northwind (wholesale) — Overall 77 · reference-grade
- **Understood:** everything material. `Revenue`→revenue, `Freight`→cost, `Units In Stock`→inventory,
  `Discount`→discount; grain `Order Line`; `Order Date` spine; **dashboard quality 0.99**; Revenue-led
  KPIs; honest "no statistically reliable root cause" narrative; Revenue $448.4M / −0.3% YoY.
- **Misunderstood:** relationship graph still inflated (**40 edges** vs ~14 real FKs).
- **Weak:** `whatToDo = None` (no action synthesised despite a full decision layer); presentation
  quality-audit 0.667; StoryPlan **arc omits decision/action beats** though the deck contains
  decision slides.
- **Overall / Enterprise / Production / Knowledge:** 77 / conditional-yes / yes / 0%.
- **Priority fix:** carry the decision into the thesis action + StoryPlan arc.

### 2.3 adventureworks (bicycle retailer/manufacturer) — Overall 47 · weakest
- **Understood:** domain retail (1.0); relationships sane (10); `Date` detected.
- **Misunderstood — serious:** the export has **no sales fact**, so `Total Children` (a customer
  demographic) surfaces as a **headline memo metric** and the dashboard KPI list is **empty**; yet the
  narrative asserts **"Sales Has Plateaued"** over data that contains no sales.
- **Missing:** revenue/units fact (dataset), any lead KPI. **Weak narrative:** trend claim with no
  supporting metric. **Weak deck:** StoryPlan degenerates to **`[opening]` only**; quality-audit 0.429.
- **Overall / Enterprise / Production / Knowledge:** 47 / no / poor / 0%.
- **Classification:** the missing fact is **F**; the fabricated "Sales Has Plateaued" narrative and the
  `Total Children` headline metric are **C / A** (the engine should have declared the limitation).
- **Priority fix:** honesty gate when no strategic measure exists → §3.5.

### 2.4 olist (e-commerce marketplace) — Overall 67 · one critical bug
- **Understood — impressively:** domain `marketplace` (1.0, metricNoun "GMV"); **6 clean FK edges**
  from zero declared FKs (44F inference working); `Item / Order Line` grain; `Order Purchase Timestamp`
  spine chosen over SLA dates; GMV-led KPIs.
- **Misunderstood — critical:** partial-first-period data yields **"Revenue grew 219.9% YoY"** and
  **"projected to grow 219,908.2% over the next 12 months (high confidence)"**, and the nonsense number
  leaks into the recommendation. Grammar break: **"Revenue is grew 219.9%"**. Product dimension columns
  (`Product Width Cm`, `Photos Qty`, `Weight G`) surface as measures.
- **Weak:** insight diversity 0.4 (repeats the concentration story).
- **Overall / Enterprise / Production / Knowledge:** 67 / **no** (the 219,908% would not survive a board
  room) / **blocked** / 0%.
- **Priority fix:** implausible-growth plausibility gate → §3.4 (**#1 credibility fix**).

### 2.5 formula1 (motorsport) — Overall 53
- **Understood:** domain `sports` (1.0); `Result` fact; custom `performance` concept on Points/Wins/
  Position; `Result Points / Standing Points / Wins` KPIs are apt.
- **Misunderstood:** **109 relationship edges** (worst explosion); circuit geo-coordinates
  `Lat / Lng / Alt` and `Milliseconds` surface as measures; **headline "Championship Performance Has
  Plateaued" directly contradicts the body "+229.6% over the period"**.
- **Weak deck:** StoryPlan `[opening]` only; quality-audit 0.429; no forecast rendered though a time
  spine exists. **Weak memo:** metrics dominated by Circuit/Race/Constructor **counts**.
- **Overall / Enterprise / Production / Knowledge:** 53 / no / marginal / 0%.
- **Priority fix:** relationship-inference guard → §3.3; trend/headline coherence → §3.5.

### 2.6 superstore (retail, flat CSV) — Overall 74
- **Understood:** `Sales`→revenue, `Profit`→profit, `Margin %`→margin, `Discount`→discount (clean);
  Sales/Profit/Margin KPIs; single-entity grain correct; **correctly** reports no time spine.
- **Dataset limitation (F):** the CSV has **no date column** → no forecast, no trend possible.
- **Misunderstood:** despite no time axis, the narrative still says **"Sales Has Plateaued"** (a trend
  verb with nothing to trend on). Memo metric changes are `None` (honest, but the headline isn't).
- **Overall / Enterprise / Production / Knowledge:** 74 / conditional-yes / yes / 0%.
- **Priority fix:** structural (non-trend) headline when no valid time spine → §3.5.

### 2.7 perfect_demo (synthetic retail, flat CSV) — Overall 76 · cleanest CSV
- **Understood:** Revenue/Units/Margin recognised; `Sale` grain; `Date` spine; forecast rendered;
  driver attribution good ("Online … fell −32% … 53% of gross Revenue movement"); dashboard 0.878.
- **Misunderstood:** headline **"Sales Is Gradually Eroding"** co-exists with **"the business is in a
  growth posture"** and a memo **+120.6% YoY** — the same partial-period vs level-trend conflict as
  Olist, milder.
- **Overall / Enterprise / Production / Knowledge:** 76 / conditional-yes / yes / 0%.
- **Priority fix:** reconcile YoY vs trend posture → §3.4/§3.5.

---

## 3. Cross-cutting issues, classification & smallest additive fix

> Classification key: **A** parser · **B** EKL knowledge gap · **C** narrative · **D** dashboard design
> · **E** presentation · **F** dataset limitation · **G** not a bug.
> Every recommendation is **additive** — no rewrites, no parallel systems.

### 3.1 Knowledge packs never fire — coverage 0% everywhere · **[B]** · SEVERITY: high (strategic)
`eklHits = 0` on all seven; every domain was resolved by the legacy `semantic_enrichment/domains.py`
KB, not by an Enterprise Knowledge pack. The Phase 48–50 knowledge layer is **dormant in practice** —
no packs cover media/music, marketplace, sports, or catalog-retail, and the `consult_knowledge` bridge
only *fills* when the legacy concept is `OTHER`, so on confident-legacy datasets it stays silent.
- **Smallest change:** (a) *author* packs (pure data, no code) for the benchmark domains — the Phase 48D
  framework already supports drop-in packs; (b) *additively widen* `knowledge_bridge.consult_knowledge`
  to also upgrade a **strategically-named measure that legacy mapped to a weak/generic concept** (e.g.
  `Total`→`other`), not only `OTHER`-role columns. No new system; extends the existing seam.

### 3.2 Generic-named revenue not recognised (chinook `Total`) · **[B]** primary / **[A]** secondary · SEVERITY: high
Revenue columns with generic names (`Total`, `Amount`) fall to concept `other`, demoting revenue below
vanity counts in KPI ranking.
- **Smallest change:** a domain-scoped synonym in an EKL pack (`invoice total → revenue`) — data-only;
  fixed automatically once §3.1 lands. Avoid a global `"total"→revenue` alias (ambiguous across domains).

### 3.3 Relationship discovery over-generates on SQLite · **[A]** · SEVERITY: high
Edge counts: chinook **77**, formula1 **109**, northwind **40** vs a handful of real FKs; olist (pure
44F inference) is clean at **6**. The statistical inference that is stem-guarded for no-PK tables is
**not** gating the surrogate-key columns of tables that *do* have PKs, so every `*Id` matches every
table's PK by small-sample value overlap.
- **Smallest change:** apply the **existing 44F name-stem requirement** to *all* SQLite FK inference
  (prefer declared FKs; require entity-stem name agreement before accepting an inferred N:1). A guard on
  the current path — no rewrite. Downstream numbers are already protected by fan-trap enforcement; this
  fixes graph quality (drill paths, centrality, join selection).

### 3.4 Partial-period YoY / projection blow-ups · **[C]** (+ figure gate) · SEVERITY: **critical**
Olist "**+219,908% projected, high confidence**" and "Revenue is grew 219.9% YoY"; perfect_demo
"+120.6% YoY" under an "eroding" headline. Caused by computing YoY/projection when the base period is a
thin partial year, then compounding it into the forecast narrative and recommendation text.
- **Smallest change:** a **plausibility gate** in the governance fact-gate / time-intelligence that,
  when the comparison base has partial coverage or |%| exceeds a sane bound, **reframes to absolute
  levels** ("from a small 2016 base") and **suppresses the % from projections/recommendations**. Fail-
  closed, additive, dataset-agnostic — mirrors the existing governance-gate pattern. **Do this first.**

### 3.5 Trend headline decoupled from evidence · **[C]** · SEVERITY: high
"Has Plateaued" appears with (F1) a +229.6% body, (superstore) no time axis, and (AW) no sales fact;
"eroding" co-exists with "growth posture" (perfect_demo).
- **Smallest change:** gate the trend-verb archetype ("Plateaued/steady/eroding") behind a **valid time
  spine + an actual flat/▼ signal**; when absent, fall back to the **structural** headline the engine
  already computes for Olist ("Concentrated in SP" / "Distributed across segments"). Selection guard in
  archetype choice — additive.

### 3.6 Vanity / non-business measures surface · **[A]** · SEVERITY: medium
`Total Children` (AW), `Lat/Lng/Alt`, `Milliseconds`, `Product Width/Height/Weight/Photos` (olist/F1)
become measures; governance prunes some vanity KPIs from tiles but **not from memo metrics** (AW's memo
still leads with `Total Children`).
- **Smallest change:** extend the existing identifier/vanity guard in
  `schema_discovery/classifier` to demote geo-coordinate and physical-dimension names, and **reuse the
  same vanity filter in the memo metric-selection** so pruning is consistent across surfaces. Additive.

### 3.7 StoryPlan degenerates + focal beat never appears · **[E]** · SEVERITY: medium
`storyArc` collapses to `[opening]` on the two thin-signal datasets (AW, F1), and
`inject_focal_beats` produced a focal Big-Number slide on **0 of 7** decks (governance removed the one
in chinook; none built elsewhere).
- **Smallest change:** (a) have the focal-beat builder fire whenever a clean, non-vanity headline
  measure exists; (b) when findings are thin, still lay a minimal situation→evidence→decision skeleton
  rather than opening-only. Additive to the existing Phase 46 wiring.

### 3.8 Presentation completeness low · **[E]** · SEVERITY: medium
Quality-audit 0.43–0.70; predictive slides frequently 0; ~30–57% of slides fail the implication/action
completeness check.
- **Smallest change:** an additive slide-completion pass that pulls the already-computed
  implication/action text onto descriptive slides. Reuses existing narrative — no new content source.

### 3.9 `industry` label always "Business" · **[D]** · SEVERITY: low
Domain detection nails media/marketplace/sports/retail, but `schema.industry` is hard-`"Business"`.
- **Smallest change:** propagate the detected domain label into `schema.industry`. Trivial, additive.

---

## 4. Readiness summary

| Dimension | Verdict | Evidence |
|---|---|---|
| **Overall Readiness** | **~65 / 100** | strong semantic core (domain/fact/time), weak narrative-credibility + zero knowledge coverage |
| **Enterprise Readiness** | **Low–Moderate** | gated by §3.4 (219,908% projection) and §3.5 (trend claims vs evidence); only northwind/superstore/perfect_demo are boardroom-safe today |
| **Production Readiness** | **Moderate** | 5/7 render cleanly; **olist blocked** (implausible %), **adventureworks poor** (empty KPIs, `Total Children`) |
| **Knowledge Coverage** | **0%** | no EKL pack fired on any dataset; legacy KB carried 100% of domain detection |

**What is genuinely strong (do not touch):** domain detection (avg ~90), fact selection & grain
reasoning, time-spine selection (incl. SLA-date avoidance on olist), the governance gate (passed +
scrubbed on all 7, `consistency 73–99`), and northwind/perfect_demo end-to-end quality.

---

## 5. Prioritised fixes (all additive)

1. **§3.4 — implausible-growth plausibility gate** *(critical; unblocks olist; protects every dataset).*
2. **§3.3 — stem-guard SQLite relationship inference** *(fixes chinook 77 / f1 109 graph quality).*
3. **§3.5 — trend headline requires a real trend signal** *(fixes AW/F1/superstore overclaims).*
4. **§3.1 + §3.2 — author EKL packs + widen the bridge to generic-named revenue** *(lifts Knowledge
   Coverage off 0%; fixes chinook revenue lead).*
5. **§3.6 — extend vanity guard to geo/physical measures + memo metrics** *(kills `Total Children`).*
6. **§3.7 / §3.8 — StoryPlan skeleton + focal beat + slide-completion** *(deck credibility).*
7. **§3.9 / §0 — propagate `industry`; warn on SQLite `file_path` misuse** *(polish).*

**Constraints honoured:** no rewrites proposed; no parallel systems; every recommendation extends an
existing seam (EKL bridge, 44F inference guard, governance fact-gate, archetype selection, Phase 46
StoryPlan, vanity guard). No platform code was modified during this audit.
