# Failure Root Cause Report — Phase 71, Step 2/4

Every failure code Phase 70 found, clustered by the deterministic RULE responsible (Step 4 — "instead of 23 wrong headlines, discover N caused by rule X").

### F020 — Narrative not executive level (52 instance(s))
  - The archetype template names a generic trend word, never the actual headline KPI's business concept.: 52 dashboard(s)

### F004 — Duplicate reasoning (48 instance(s))
  - No cross-surface semantic-deduplication pass runs between drivers/risks/recommendations before rendering.: 48 dashboard(s)

### F005 — Forecast generic (36 instance(s))
  - forecast_why() computes explanation from statistical signals only (history length, quality label, growth %) — never a named business driver.: 36 dashboard(s)

### F003 — Recommendation unsupported (34 instance(s))
  - Minimum supporting-evidence count is ~1 signal, not the mission's own '>=3 independent signals' bar.: 34 dashboard(s)

### F011 — No actionable recommendation (34 instance(s))
  - The action field is not required to be non-empty before a Recommendation is emitted.: 34 dashboard(s)

### F006 — Business objective missing (33 instance(s))
  - The narrative/summary builder does not consult authored or derived Executive Objectives when selecting what to discuss.: 33 dashboard(s)

### F012 — Over-focus on one KPI (24 instance(s))
  - Section-level metric selection reuses the lead/focus metric everywhere instead of diversifying by section intent.: 24 dashboard(s)

### F001 — Wrong headline KPI (23 instance(s))
  - ROLE_TIER_SCORE (currency-additive tier-1) outranks a ratio/rate tier-2 KPI when the metric is unauthored in the resolved Knowledge Pack.: 23 dashboard(s)

### F008 — Confidence inconsistent (16 instance(s))
  - The confidence LABEL (Low/Good/High) is derived independently of the weighted score, so the two can drift apart.: 16 dashboard(s)

### F018 — Metric selected because of absolute magnitude only (14 instance(s))
  - ROLE_TIER_SCORE privileges CURRENCY_ADDITIVE (tier-1) over RATIO (tier-2) by construction — additivity metadata, not business signal (v2.0's own root-cause finding).: 14 dashboard(s)

### F014 — Contribution exceeds logical bounds (13 instance(s))
  - contribution_pct is not clamped or validated against a [-100, 100] bound at construction time.: 13 dashboard(s)

### F007 — Driver unsupported (7 instance(s))
  - No minimum confidence/evidence floor is enforced before a Driver is rendered.: 7 dashboard(s)

### F019 — Repeated sentence (5 instance(s))
  - No exact-text dedup pass runs across rendered narrative blocks before display.: 5 dashboard(s)

### F002 — Money bias (2 instance(s))
  - classify_metric()'s unauthored-fallback branch promotes tier-1 currency metrics to EXECUTIVE by default.: 2 dashboard(s)