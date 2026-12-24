# Dashboard Schema

Purpose:
Defines the semantic structure of AI-generated business intelligence dashboards.

The transformer-based BI LLM generates dashboards using this schema.

The frontend renderer dynamically renders dashboards from the schema.

The schema supports:
- KPI cards
- charts
- forecasting
- AI insights
- layouts
- themes
- filters
- reactive updates
- Power BI style analytics

## Top-Level Dashboard Structure

```json
{
  "dashboardId": "",
  "title": "",
  "description": "",
  "industry": "",
  "theme": {},
  "filters": [],
  "sections": [],
  "widgets": [],
  "layouts": [],
  "insights": [],
  "forecasting": {}
}
```
## Filter Schema

```json
{
  "id": "date_filter",
  "type": "date_range",
  "field": "Date",
  "value": {
    "start": "",
    "end": ""
  }
}
```
Supported filter types:
- dropdown
- multiselect
- date_range
- search
- slider

## Section Schema

```json
{
  "id": "sales_section",
  "title": "Sales Analytics",
  "description": "Revenue and customer analytics"
}
```
## KPI Widget Schema

```json
{
  "id": "total_revenue",
  "type": "kpi",
  "section": "executive_summary",
  "title": "Total Revenue",
  "metric": "Revenue_INR",
  "aggregation": "SUM",
  "format": "currency",
  "comparison": {
    "type": "percentage_change",
    "previousPeriod": true
  }
}
```
## Chart Widget Schema

```json
{
  "id": "revenue_trend",
  "type": "chart",
  "section": "sales_section",
  "chartType": "line",
  "title": "Revenue Trend",
  "xAxis": "Date",
  "yAxis": "Revenue_INR",
  "aggregation": "SUM",
  "filters": ["date_filter"],
  "style": {
    "showLegend": true,
    "smoothLines": true
  }
}
```
Supported chart types:
- line
- bar
- stacked_bar
- area
- pie
- donut
- scatter
- heatmap
- treemap
- radar
- funnel

## Table Widget Schema

```json
{
  "id": "vendor_table",
  "type": "table",
  "title": "Top Vendors",
  "columns": [
    "Vendor",
    "Revenue",
    "Profit"
  ],
  "sortable": true,
  "pagination": true
}
```
## Forecast Widget Schema

```json
{
  "id": "revenue_forecast",
  "type": "forecast",
  "section": "forecasting_section",
  "model": "mamba_ssm",
  "metric": "Revenue_INR",
  "forecastDays": 30,
  "confidenceInterval": true,
  "anomalyDetection": true
}
```

## Insight Widget Schema

```json
{
  "id": "insight_1",
  "type": "insight",
  "title": "Revenue Insight",
  "text": "South region showed strongest revenue growth due to premium fuel adoption.",
  "severity": "positive"
}
```
## Layout Schema

```json
{
  "widgetId": "revenue_trend",
  "x": 0,
  "y": 0,
  "w": 6,
  "h": 4
}
```
## Advanced Theme Schema

```json
{
  "themeId": "nvidia_ai",

  "colors": {
    "primary": "#76B900",
    "secondary": "#00E5A8",
    "background": "#0B0F19",
    "surface": "#111827",
    "card": "#151B2E",

    "textPrimary": "#FFFFFF",
    "textSecondary": "#A1A1AA",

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

    "chartGradient": [
      "#76B900",
      "#00E5A8"
    ]
  },

  "glassmorphism": {
    "enabled": true,
    "blur": 24,
    "opacity": 0.15,
    "borderOpacity": 0.2
  },

  "shadows": {
    "cardShadow": "0px 8px 32px rgba(0,0,0,0.35)",
    "glowShadow": "0px 0px 20px rgba(118,185,0,0.35)"
  },

  "typography": {
    "titleFont": "Inter",
    "bodyFont": "DM Sans",
    "monoFont": "JetBrains Mono",

    "sizes": {
      "hero": 48,
      "title": 32,
      "subtitle": 24,
      "body": 16,
      "caption": 12
    }
  },

  "borderRadius": {
    "card": 24,
    "button": 16,
    "widget": 20
  },

  "charts": {
    "palette": [
      "#76B900",
      "#00E5A8",
      "#3B82F6",
      "#8B5CF6",
      "#F59E0B"
    ],

    "gridOpacity": 0.1,
    "axisColor": "#94A3B8"
  },

  "animations": {
    "transitionSpeed": 300,
    "hoverScale": 1.03,
    "chartAnimation": true
  }
}
```
Supported themes:
- PowerBI_Modern
- Bloomberg_Terminal
- NVIDIA_AI
- McKinsey_Consulting
- Cyberpunk_Analytics
- Executive_Dark
- Startup_Modern
- Microsoft_Fluent
- Apple_Minimal
- Canva_Creative


## AI Generation Principles

The transformer-based BI LLM should:
- generate dashboard structures
- generate KPI widgets
- generate chart widgets
- generate forecasting widgets
- generate AI insights
- generate layouts
- select themes
- generate narratives

The frontend renderer should only render schema output.

Business logic must not be hardcoded into components.

## Transformer Compatibility

The dashboard schema is designed for structured transformer outputs.

All

