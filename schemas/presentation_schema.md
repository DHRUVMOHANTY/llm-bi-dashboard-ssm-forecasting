# Presentation Schema

Purpose:
Defines the semantic structure of AI-generated presentations.

The transformer-based BI LLM generates presentation configurations using this schema.

The presentation renderer dynamically generates slides from schema output.

The schema supports:
- AI-generated slides
- storytelling
- executive summaries
- forecasting slides
- infographic layouts
- themes
- verbosity levels
- animations
- slide narratives
- PPT exports

## Top-Level Presentation Structure

```json
{
  "presentationId": "",
  "title": "",
  "subtitle": "",
  "theme": {},
  "verbosity": "medium",
  "slideCount": 10,
  "slides": [],
  "branding": {},
  "animations": {},
  "speakerNotes": true
}
```
## Supported Verbosity Levels

- minimal
- medium
- detailed
Minimal:
- visual-heavy
- short text
- KPI-focused

Medium:
- balanced visuals and explanations

Detailed:
- consulting-style
- strategic commentary
- forecasting analysis
- speaker notes

## Supported Slide Types

- HeroSlide
- KPISlide
- ChartSlide
- ForecastSlide
- InsightSlide
- StrategySlide
- ComparisonSlide
- TimelineSlide
- TableSlide
- NarrativeSlide
- SummarySlide
- RecommendationSlide
- InfographicSlide

## Hero Slide Schema

```json
{
  "id": "slide_1",

  "type": "hero",

  "layout": "hero_centered",

  "title": "HPCL Retail Revenue Analysis",

  "subtitle": "AI-generated business intelligence report",

  "theme": "nvidia_ai",

  "backgroundVisual": "executive_gradient",

  "animations": true
}
```
## KPI Slide Schema

```json
{
  "id": "slide_2",

  "type": "kpi",

  "title": "Executive KPI Summary",

  "kpis": [
    {
      "label": "Revenue Growth",
      "value": "18%",
      "trend": "positive"
    }
  ]
}
```
## Chart Slide Schema

```json
{
  "id": "slide_3",

  "type": "chart",

  "title": "Revenue Trends",

  "chart": {
    "chartType": "line",
    "metric": "Revenue_INR",
    "groupBy": "Date"
  },

  "summary": "Revenue increased steadily across metro regions."
}
```
## Forecast Slide Schema

```json
{
  "id": "slide_4",

  "type": "forecast",

  "model": "mamba_ssm",

  "metric": "Revenue_INR",

  "forecastDays": 30,

  "confidenceInterval": true,

  "summary": "Forecast predicts continued growth in metro regions."
}
```
## Insight Slide Schema

```json
{
  "id": "slide_5",

  "type": "insight",

  "title": "Regional Insights",

  "insights": [
    "South region outperformed forecasts.",
    "Premium fuel demand increased."
  ]
}
```
## Narrative Slide Schema

```json
{
  "id": "slide_6",

  "type": "narrative",

  "title": "Market Analysis",

  "text": "AI analysis indicates strong growth momentum driven by premium fuel adoption in metro regions."
}
```

## Recommendation Slide Schema

```json
{
  "id": "slide_7",

  "type": "recommendation",

  "title": "Strategic Recommendations",

  "recommendations": [
    "Increase premium fuel marketing.",
    "Expand metro retail campaigns."
  ]
}
```

## Infographic Slide Schema

```json
{
  "id": "slide_8",

  "type": "infographic",

  "title": "Fuel Distribution Overview",

  "visualStyle": "executive_infographic"
}
```
## Presentation Design Token System

Presentation themes must support:
- PPT export compatibility
- Google Slides compatibility
- PDF rendering compatibility
- high contrast readability
- executive presentation aesthetics
- projector-safe color grading
- presentation-safe typography
- animation-safe rendering

Presentation themes are separate from dashboard themes.
```
## Advanced Presentation Theme Schema

```json
{
  "themeId": "nvidia_ai_presentation",

  "mode": "dark",

  "colors": {
    "primary": "#76B900",
    "secondary": "#00E5A8",

    "background": "#0B0F19",
    "surface": "#111827",

    "titleText": "#FFFFFF",
    "bodyText": "#D1D5DB",

    "accent": "#3B82F6",

    "success": "#10B981",
    "warning": "#F59E0B",
    "danger": "#EF4444"
  },

  "gradients": {
    "heroGradient": [
      "#0B0F19",
      "#111827",
      "#1E293B"
    ],

    "slideGradient": [
      "#111827",
      "#1F2937"
    ]
  },

  "typography": {
    "heroFont": "Inter",
    "titleFont": "Inter",
    "bodyFont": "DM Sans",

    "sizes": {
      "hero": 44,
      "title": 28,
      "subtitle": 20,
      "body": 16,
      "caption": 12
    },

    "weights": {
      "hero": 700,
      "title": 600,
      "body": 400
    }
  },

  "spacing": {
    "slidePadding": 48,
    "sectionGap": 24,
    "cardGap": 16
  },

  "borderRadius": {
    "card": 20,
    "image": 16,
    "chart": 18
  },

  "shadows": {
    "cardShadow": "soft",
    "chartGlow": true
  },

  "charts": {
    "palette": [
      "#76B900",
      "#00E5A8",
      "#3B82F6",
      "#8B5CF6",
      "#F59E0B"
    ],

    "gridOpacity": 0.08,

    "axisColor": "#94A3B8",

    "smoothLines": true
  },

  "glassmorphism": {
    "enabled": true,
    "blur": 24,
    "opacity": 0.12
  },

  "exportCompatibility": {
    "powerpointSafe": true,
    "googleSlidesSafe": true,
    "pdfSafe": true
  }
}
```
## Presentation Color Scale System

```json
{
  "primaryScale": {
    "50": "#F0FDF4",
    "100": "#DCFCE7",
    "200": "#BBF7D0",
    "300": "#86EFAC",
    "400": "#4ADE80",
    "500": "#22C55E",
    "600": "#16A34A",
    "700": "#15803D",
    "800": "#166534",
    "900": "#14532D"
  }
}
```
## PPT Export Principles
Slides must:
- maintain layout consistency during export
- preserve typography
- preserve chart gradients
- preserve color grading
- preserve spacing
- preserve visual hierarchy
- support widescreen PPT format
- support PDF rendering
- support Google Slides rendering

Themes must remain visually consistent across:
- web renderer
- PPT export
- PDF export
- presentation mode


## Supported Presentation Styles

- Executive_Consulting
- Bloomberg_Finance
- NVIDIA_AI
- Apple_Minimal
- Startup_Pitch
- Canva_Creative
- Cyberpunk_Analytics
- Microsoft_Fluent
- Luxury_Corporate
- Investor_Deck

## AI Theme Selection Rules

The transformer-based BI LLM should select themes based on:
- presentation purpose
- business domain
- audience type
- verbosity level
- storytelling style
- visualization density

Examples:

Executive business review
→ McKinsey_Consulting

AI analytics presentation
→ NVIDIA_AI

Startup investor pitch
→ Startup_Pitch

Financial forecasting report
→ Bloomberg_Finance

## Export Rendering Principles

The slide renderer must:
- optimize layouts for PPT export
- optimize layouts for PDF rendering
- avoid overflow clipping
- avoid typography scaling issues
- preserve chart readability
- preserve infographic alignment
- preserve color grading
- preserve gradients during export

The rendering engine should generate:
- export-safe layouts
- presentation-safe spacing
- high-resolution charts
- widescreen slide formatting

## Animation Schema

```json
{
  "transition": "fade",

  "duration": 300,

  "chartAnimations": true,

  "kpiReveal": true
}
```
## Speaker Notes Schema

```json
{
  "enabled": true,

  "notes": "Discuss growth acceleration in metro markets."
}
```
## AI Generation Principles

The transformer-based BI LLM should:
- generate slide structures
- generate storytelling flow
- generate titles
- generate summaries
- generate executive narratives
- generate forecasting commentary
- select themes
- generate layouts
- generate recommendations

The renderer should only render schema output.

Business logic must not be hardcoded into slide components.

## Final Architecture Flow

Dataset
→ Schema Extraction
→ Transformer BI LLM
→ Presentation JSON Generation
→ SSM Forecast Integration
→ Slide Renderer
→ PPT Export

## Transformer Compatibility

The presentation schema is designed for structured transformer outputs.

All presentation generation models must generate outputs compatible with this schema.

The transformer should:

* generate valid slide structures
* generate valid storytelling flows
* generate valid themes
* generate export-safe layouts
* generate presentation-safe typography
* generate valid forecasting slides
* generate structured narratives

The transformer must output:

* semantic presentation JSON
* structured slide definitions
* export-safe presentation layouts

The transformer must NOT:

* generate raw PowerPoint XML
* generate raw HTML layouts
* generate frontend rendering logic

The slide renderer is responsible for rendering presentation schema outputs.

The presentation schema acts as the semantic contract between:

* transformer reasoning
* slide rendering
* PPT export
* theme engine
* storytelling engine
* forecasting integration
