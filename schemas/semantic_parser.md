# Semantic Parser Architecture

## Purpose

The semantic parser converts uploaded datasets into structured business intelligence metadata for transformer reasoning.

The parser acts as the cognition bridge between:

* raw CSV datasets
* transformer schema generation
* forecasting orchestration
* dashboard generation
* presentation generation

---

# Core Responsibilities

## 1. Column Type Detection

Detect:

* numeric columns
* categorical columns
* datetime columns
* text columns
* boolean columns

---

## 2. Measure Detection

Identify business metrics:

* revenue
* sales
* profit
* margin
* growth
* quantity
* customers

Measures should include:

* aggregation strategy
* formatting strategy
* KPI suitability
* forecasting suitability

---

## 3. Dimension Detection

Identify:

* region
* city
* category
* product
* department
* segment
* channel

Dimensions should include:

* cardinality
* hierarchy potential
* grouping suitability

---

## 4. Time-Series Detection

Detect:

* daily data
* weekly data
* monthly data
* quarterly data
* yearly data

Determine:

* continuity
* missing periods
* seasonality candidates
* forecast readiness

---

## 5. Forecast Candidate Detection

Identify metrics suitable for:

* Mamba SSM forecasting
* trend prediction
* anomaly detection

Rules:

* minimum sequence length
* time consistency
* variance thresholds

---

## 6. Relationship Detection

Detect:

* measure-to-dimension relationships
* category distributions
* correlations
* regional performance patterns

---

## 7. KPI Candidate Detection

Rank columns for:

* KPI cards
* executive summaries
* insight generation

Criteria:

* business significance
* variance
* trendability
* aggregation quality

---

## 8. Visualization Suitability

Recommend:

* line charts
* bar charts
* stacked bars
* pie charts
* heatmaps
* treemaps
* radar charts

Based on:

* datatype combinations
* cardinality
* temporal structure
* category depth

---

## 9. Executive Narrative Signals

Extract:

* strongest growth
* strongest decline
* anomalies
* regional outliers
* category leaders
* forecast risks

These signals later feed:

* presentation narratives
* recommendation engine
* executive insights

---

## Output Contract

The parser outputs:

* typed semantic metadata
* chart recommendations
* KPI candidates
* forecasting candidates
* narrative signals

This metadata becomes the transformer input context for:

* DashboardSchema generation
* PresentationSchema generation
* executive storytelling
* AI recommendations
