# System Architecture

Purpose:
Defines the architecture of the transformer-based AI business intelligence and presentation platform.

The platform supports:

* AI-generated dashboards
* AI-generated presentations
* SSM forecasting
* PPT exports
* dashboard rendering
* slide rendering
* AI storytelling
* semantic BI generation
* advanced themes
* Dockerized AI inference
* GPU acceleration
* CUDA-based forecasting
* structured AI orchestration

---

# High-Level Architecture Flow

Dataset Upload
→ Schema Extraction
→ Dataset Analysis
→ Transformer BI LLM
→ Dashboard JSON Generation
→ Presentation JSON Generation
→ SSM Forecasting
→ AI Narrative Generation
→ Dashboard Renderer
→ Slide Renderer
→ PPT/PDF Export

---

# Core System Principles

The platform must remain:

* schema-driven
* AI-native
* modular
* renderer-based
* export-safe
* forecasting-ready
* GPU-ready
* Dockerized
* scalable

The transformer layer generates semantic structures.

Frontend renderers only render schema outputs.

Business logic must remain outside renderers.

---

# Frontend Architecture

```text
frontend/
│
├── dashboard_v2/
│   ├── renderer/
│   ├── widgets/
│   ├── layouts/
│   ├── themes/
│   ├── charts/
│   ├── store/
│   ├── filters/
│   └── forecasting/
│
├── presentation_engine_v2/
│   ├── renderer/
│   ├── slides/
│   ├── layouts/
│   ├── themes/
│   ├── animations/
│   ├── export/
│   └── storytelling/
│
├── shared/
│   ├── ui/
│   ├── theme_engine/
│   ├── utilities/
│   └── schema_types/
│
└── app/
```

---

# Frontend Technology Stack

Frontend Framework:

* Next.js
* React
* TypeScript

UI:

* TailwindCSS
* Framer Motion

Charts:

* Apache ECharts

Layouts:

* react-grid-layout

State Management:

* Zustand

Presentation Rendering:

* custom slide renderer

Exports:

* pptxgenjs
* PDF rendering

---

# Backend Architecture

```text
backend/
│
├── api/
├── orchestration/
├── ai_agents/
├── dataset_parser/
├── dashboard_generation/
├── presentation_generation/
├── forecasting/
├── export_engine/
├── schema_engine/
└── storage/
```

---

# Backend Technology Stack

Backend Framework:

* FastAPI

Database:

* PostgreSQL

Caching:

* Redis

Task Queue:

* Celery

Storage:

* S3-compatible object storage

---

# Transformer BI LLM Layer

Responsibilities:

* understand dataset schema
* understand business context
* generate dashboard JSON
* generate presentation JSON
* generate narratives
* generate executive insights
* generate KPI suggestions
* generate recommendations
* select themes
* select layouts
* answer BI questions
* generate storytelling flows

The transformer outputs:

* dashboard schema JSON
* presentation schema JSON

The transformer does NOT:

* render frontend
* render charts
* render PPT directly
* generate raw UI code

---

# Supported Transformer Models

Supported models:

* Qwen 7B
* Llama 3 8B
* Mistral 7B
* Phi-3

The transformer layer must support:

* fine-tuning
* instruction tuning
* LoRA training
* quantization
* structured JSON outputs

---

# Transformer Training Pipeline

Training data consists of:

* dataset schema → dashboard JSON
* prompt → presentation JSON
* KPI data → executive narrative
* forecast data → business commentary
* dashboard request → layout generation
* presentation request → storytelling structure

Training format:

* instruction tuning
* structured JSON outputs

The system must support:

* synthetic instruction generation
* schema generation
* BI reasoning fine-tuning

---

# Dataset Pipeline

Flow:
CSV Upload
→ Schema Extraction
→ Dataset Analysis
→ Measure/Dimension Detection
→ Relationship Detection
→ Time-Series Detection
→ Transformer Prompt Construction
→ Dashboard Generation
→ Presentation Generation

Dataset parser responsibilities:

* infer datatypes
* detect measures
* detect dimensions
* detect time-series columns
* detect relationships
* detect forecasting candidates

---

# SSM Forecasting Layer

Responsibilities:

* revenue forecasting
* KPI prediction
* anomaly detection
* demand forecasting
* trend prediction
* sequential modeling

Technology:

* PyTorch
* Mamba SSM

Outputs:

* future predictions
* confidence intervals
* anomaly scores
* forecast summaries

The SSM layer is separate from the transformer reasoning layer.

---

# Forecasting Architecture

```text
forecasting/
│
├── models/
├── training/
├── inference/
├── api/
├── datasets/
├── checkpoints/
└── utilities/
```

---

# Forecasting Training Pipeline

Training Flow:
Time-Series Dataset
→ Sequence Preparation
→ Mamba SSM Training
→ Validation
→ Checkpoint Saving
→ Inference API

Supported forecasting:

* revenue forecasting
* sales forecasting
* customer forecasting
* KPI prediction
* anomaly forecasting

---

# Theme Engine

Responsibilities:

* apply design tokens
* apply gradients
* apply typography
* apply color scales
* apply chart palettes
* apply animation styles
* support dashboard themes
* support presentation themes

Themes must support:

* dashboards
* presentations
* PPT export
* PDF export
* dark/light modes

---

# Theme Architecture

```text
themes/
│
├── dashboards/
│   ├── nvidia_ai.json
│   ├── bloomberg_terminal.json
│   ├── mckinsey_consulting.json
│   └── startup_modern.json
│
├── presentations/
│   ├── executive_dark.json
│   ├── investor_pitch.json
│   ├── canva_creative.json
│   └── luxury_corporate.json
│
└── shared/
```

---

# Dashboard Renderer

Responsibilities:

* dynamically render dashboard JSON
* render widgets
* render layouts
* apply themes
* apply filters
* support forecasting overlays
* support reactive updates

The renderer contains NO business intelligence logic.

---

# Slide Renderer

Responsibilities:

* dynamically render presentation JSON
* render slides
* render narratives
* render charts
* render infographics
* apply themes
* support export-safe layouts
* support widescreen formatting

The renderer contains NO business logic.

---

# PPT Export Engine

Responsibilities:

* generate PowerPoint presentations
* preserve themes
* preserve gradients
* preserve layouts
* preserve chart styling
* preserve typography
* support widescreen format

Exports:

* PPTX
* PDF
* Google Slides-compatible layouts

---

# Export Rendering Principles

The rendering engine must:

* optimize layouts for PPT export
* optimize layouts for PDF rendering
* preserve typography
* preserve gradients
* preserve chart readability
* preserve infographic alignment
* preserve color grading
* preserve widescreen formatting

The system must generate:

* export-safe layouts
* presentation-safe spacing
* high-resolution charts
* presentation-safe typography

---

# AI Agent Layer

Supported AI agents:

* Dashboard Composer Agent
* Presentation Planning Agent
* Forecast Commentary Agent
* Theme Selection Agent
* Insight Generation Agent
* Storytelling Agent

Responsibilities:

* orchestrate transformer prompts
* generate structured outputs
* manage semantic workflows
* generate narratives
* generate recommendations

---

# Dockerized AI Architecture

The AI platform must use Dockerized services.

All AI inference should be API-driven.

Frontend must never directly run:

* CUDA
* PyTorch
* Mamba
* transformer inference

---

# Container Architecture

```text
services/
│
├── frontend/
├── backend/
├── transformer/
├── forecasting/
├── postgres/
└── redis/
```

---

# Docker Technology Stack

Containers:

* Docker
* Docker Compose

Operating System:

* Linux
* Ubuntu 22.04

GPU:

* NVIDIA CUDA

Inference:

* PyTorch
* CUDA acceleration

---

# Transformer Container

Responsibilities:

* transformer inference
* JSON generation
* narrative generation
* semantic orchestration

Technology:

* PyTorch
* Hugging Face Transformers
* FastAPI

---

# Forecasting Container

Responsibilities:

* Mamba SSM inference
* forecasting APIs
* anomaly prediction
* sequential modeling

Technology:

* PyTorch
* mamba-ssm
* causal-conv1d
* CUDA

---

# Docker Principles

The system should:

* isolate dependencies
* isolate CUDA environments
* support reproducible builds
* support GPU acceleration
* support scalable inference

Version 1 deployment:

* Docker Compose

Future scaling:

* Kubernetes
* distributed inference

---

# CUDA Requirements

The platform requires:

* NVIDIA GPU
* CUDA Toolkit
* Linux-compatible CUDA drivers

Recommended development environment:

* Windows + WSL2 + Docker + CUDA
  OR
* native Ubuntu Linux

---
## Schema References

The dashboard generation system follows:

* schemas/dashboard_schema.md

The presentation generation system follows:

* schemas/presentation_schema.md

The transformer BI LLM must generate outputs compatible with these schemas.

All frontend renderers must dynamically render schema outputs.

Schemas act as the semantic contract between:

* transformer reasoning
* frontend rendering
* forecasting integration
* PPT export
* theme engine
* AI orchestration

# Final Architecture Flow

Dataset Upload
→ Schema Extraction
→ Transformer BI LLM
→ Dashboard JSON Generation
→ Presentation JSON Generation
→ SSM Forecasting
→ AI Narrative Generation
→ Dashboard Renderer
→ Slide Renderer
→ PPT/PDF Export
→ Final AI-native BI Platform
