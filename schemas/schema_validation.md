# Schema Validation Architecture

## Purpose

The schema validation layer ensures all AI-generated outputs remain:

* structurally valid
* renderer-compatible
* export-safe
* forecasting-compatible
* theme-compatible

This layer protects the platform from invalid transformer outputs.

---

# Validation Pipeline

Transformer Output
→ Schema Validation
→ Auto Repair
→ Compatibility Check
→ Renderer
→ Export Engine

---

# DashboardSchema Validation

## Required Checks

### 1. Widget Validation

Ensure:

* widgetType exists
* widgetId is unique
* supported chart types only
* valid KPI structures
* valid forecast structures

Invalid widgets:

* removed safely
* or repaired automatically

---

### 2. Layout Validation

Validate:

* no overlapping widgets
* positive width/height
* grid bounds respected
* responsive breakpoints valid

Repair Rules:

* auto-resize oversized widgets
* auto-stack overlapping widgets
* normalize invalid coordinates

---

### 3. Theme Compatibility

Ensure:

* valid theme exists
* chart palette compatible
* typography tokens valid
* contrast ratios acceptable

Fallback:

* executive_dark theme

---

### 4. Forecast Validation

Ensure:

* valid forecast horizon
* confidence intervals valid
* historical data exists
* sufficient sequence length

Fallback:

* disable forecast widget gracefully

---

# PresentationSchema Validation

## Slide Validation

Validate:

* supported slide types only
* narrative blocks exist
* chart references valid
* recommendation structures complete

---

## Export Safety Validation

Ensure:

* no overflow content
* widescreen-safe layouts
* PPT-safe typography
* image-safe rendering

---

# Auto Repair System

## Repair Strategies

### Missing Fields

* infer defaults
* inject fallback values

### Invalid Layouts

* normalize grid positions
* resize oversized cards

### Invalid Charts

* fallback to bar chart
* simplify data structure

### Invalid Themes

* fallback to executive_dark

---

# Retry Strategy

If validation fails:

1. repair schema
2. retry transformer generation
3. fallback to safe baseline layout

---

# Future Expansion

Future versions may support:

* semantic validation
* visual quality scoring
* layout optimization scoring
* AI self-repair loops
* reinforcement validation
