import axios from 'axios'
import type {
  Dataset, DatasetPreview,
  Analysis, AnalysisRequest,
  Forecast, ForecastRequest,
  WidgetForecastRequest, WidgetForecastResponse,
  GenerateRequest,
  GeneratedDashboardResponse,
  GeneratedPresentationResponse,
} from '@/shared/schema_types'
import type { DashboardMeta, DashboardSchema } from '@/shared/schema_types/dashboard'

const http = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL ?? 'http://127.0.0.1:8000',
  headers: { 'Content-Type': 'application/json' },
})

// ── Datasets ──────────────────────────────────────────────────────
export const datasetsApi = {
  upload: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return http.post<Dataset>('/api/datasets/upload', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  list: () => http.get<Dataset[]>('/api/datasets'),
  get: (id: string) => http.get<Dataset>(`/api/datasets/${id}`),
  preview: (id: string, rows = 50) =>
    http.get<DatasetPreview>(`/api/datasets/${id}/preview`, { params: { rows } }),
  delete: (id: string) => http.delete(`/api/datasets/${id}`),
}

// ── Analysis ──────────────────────────────────────────────────────
export const analysisApi = {
  create: (body: AnalysisRequest) => http.post<Analysis>('/api/analysis', body),
  get: (id: string) => http.get<Analysis>(`/api/analysis/${id}`),
  list: (dataset_id?: string) =>
    http.get<Analysis[]>('/api/analysis', { params: dataset_id ? { dataset_id } : {} }),
}

// ── Forecasting (dataset-tied, DB-persisted) ──────────────────────
export const forecastingApi = {
  create: (body: ForecastRequest) => http.post<Forecast>('/api/forecasting', body),
  get: (id: string) => http.get<Forecast>(`/api/forecasting/${id}`),
  list: (dataset_id?: string) =>
    http.get<Forecast[]>('/api/forecasting', { params: dataset_id ? { dataset_id } : {} }),
}

// ── Widget forecast (stateless — no dataset_id, no DB) ────────────
// Used by ForecastWidget and ForecastSlide for live Mamba inference.
export const forecastApi = {
  run: (body: WidgetForecastRequest) =>
    http.post<WidgetForecastResponse>('/api/forecast', body, { timeout: 90_000 }),
}

// ── Dashboard ─────────────────────────────────────────────────────
export interface RuntimeInsight {
  text: string
  severity?: string
  source?: string
  tags?: string[]
  title?: string
}
export interface RuntimeRecommendation {
  title: string
  description: string
  priority?: string
}
export interface RuntimeNarrative {
  archetype: string
  archetypeLabel: string
  summary: string
  insights: RuntimeInsight[]
  recommendations: RuntimeRecommendation[]
  rowCount: number
}
export interface DashboardQueryResponse {
  widgetData: Record<string, Record<string, unknown>>
  narrative?: RuntimeNarrative
  rowCount: number
  totalRows: number
  timings?: Record<string, number>
}

export interface DashboardQueryPayload {
  filters: Record<string, unknown>
  cognitionMode?: string | null
  archetypeOverride?: string | null
}

export interface InsertKpiResult {
  widget: Record<string, unknown>
  layout: { w: number; h: number; minW?: number; minH?: number }
  matched: { column: string; title: string }
}

export interface InsertChartResult {
  widget: Record<string, unknown>
  layout: { w: number; h: number; minW?: number; minH?: number }
  matched: { measure: string; dimension: string; chartType: string }
}

// Smart KPI & Chart Picker (UX Sprint) — read-only discovery, GET /api/dashboard/{id}/picker.
export interface PickerKpi {
  name: string
  semanticType: 'currency' | 'percentage' | 'ratio' | 'count' | 'index' | 'duration'
    | 'boolean' | 'score' | 'forecast_only' | 'unknown'
  unit: string
  aliases: string[]
}
export interface PickerOptions {
  kpis: PickerKpi[]
  hasTimeDimension: boolean
  hasCategoricalDimension: boolean
  kpiCount: number
}

export const dashboardApi = {
  list: () => http.get<DashboardMeta[]>('/api/dashboards'),
  get: (id: string) => http.get<DashboardSchema>(`/api/dashboard/${id}`),
  query: (id: string, payload: DashboardQueryPayload) =>
    http.post<DashboardQueryResponse>(`/api/dashboard/${id}/query`, payload, { timeout: 60_000 }),
  // Semantic widget insertion — "add a profitability KPI" → data-backed KPI widget.
  // `kpiName`, when given (from the Smart Picker), is the exact discovered name and skips fuzzy
  // text matching entirely — `query` remains for the legacy free-text flow.
  insertKpi: (id: string, query: string, kpiName?: string) =>
    http.post<InsertKpiResult>(`/api/dashboard/${id}/insert-kpi`, { query, kpiName }, { timeout: 60_000 }),
  // "add a revenue trend" / "units by region" → data-backed chart widget. `chartType`/
  // `dimensionName`, when given (from the Smart Picker), are honoured directly where the
  // backend's insertion path supports them — see CHART_DISCOVERY.md/WIDGET_INSERTION_REPORT.md
  // for exactly which catalog types are guaranteed vs best-effort.
  insertChart: (id: string, query: string, opts?: { kpiName?: string; chartType?: string; dimensionName?: string }) =>
    http.post<InsertChartResult>(`/api/dashboard/${id}/insert-chart`,
      { query, ...opts }, { timeout: 60_000 }),
  // Every discoverable KPI for this dashboard's source, semantically classified — powers the
  // Smart KPI & Chart Picker's searchable dropdown instead of a blind free-text box.
  pickerOptions: (id: string) => http.get<PickerOptions>(`/api/dashboard/${id}/picker`, { timeout: 20_000 }),
}

// ── Presentations ─────────────────────────────────────────────────
export interface PresentationMeta {
  presentationId: string
  title: string
  subtitle?: string
  slideCount: number
  verbosity?: string
}

export interface RefineResult { text: string; directive: string }

export const presentationsApi = {
  list: () => http.get<PresentationMeta[]>('/api/presentations'),
  get: (id: string) => http.get<Record<string, unknown>>(`/api/presentation/${id}`),
  // Block-level AI text refinement (rewrite / executive / analytical / simplify).
  refineText: (body: { text: string; directive: string; context?: Record<string, unknown> }) =>
    http.post<RefineResult>('/api/presentation/refine-text', body, { timeout: 60_000 }),
}

// ── Generate (AI pipeline) ────────────────────────────────────────
// timeout=120s — transformer inference can take ~20s, repair another ~5s
export const generateApi = {
  dashboard: (body: GenerateRequest) =>
    http.post<GeneratedDashboardResponse>('/api/generate/dashboard', body, { timeout: 120_000 }),
  presentation: (body: GenerateRequest) =>
    http.post<GeneratedPresentationResponse>('/api/generate/presentation', body, { timeout: 120_000 }),
}

// ── Communication Studio (Phase 19) ───────────────────────────────
// Intent-driven generation. /plan parses + plans (fast, no generation); /generate
// runs the existing deterministic pipeline with the planned knobs.
export interface StudioControls {
  surface?: string | null
  archetype?: string | null   // '' / 'auto' clears the override (data decides)
  density?: string | null
  theme?: string | null
}
export interface CommunicationIntent {
  surface: string
  audience: string
  archetype: string | null
  tone: string
  density: string
  focus: string[]
  risk_growth: string | null
  time_framing: string | null
  matched: Record<string, string>
  confidence: number
  raw_prompt: string
}
export interface CommunicationPlan {
  surface: string
  verbosity: string
  archetype_override: string | null
  theme: string | null
  audience: string
  tone: string
  focus_terms: string[]
  focus_columns: string[]
  storytelling_intensity: number
  user_intent: string
  rationale: string[]
}
export interface StudioDatasetSummary {
  id: string
  name: string
  measures: string[]
  dimensions: string[]
  forecastReady: boolean
}
export interface StudioSuggestion {
  id: string
  label: string
  reason: string
  patch: Record<string, string>
  prompt_suffix: string | null
}
export interface SurfaceDesign {
  surface: string
  style_mode: string | null
  cinematic_boost: number
  font_preset: string | null
  accent_grade: string | null
  visual_mode: string | null
  density_boost: number
  story_overlays: boolean
  design_name: string
  layout_label: string
  accent_hex: string
  rationale: string[]
}
export interface StudioPlanResult {
  intent: CommunicationIntent
  plan: CommunicationPlan
  suggestions: StudioSuggestion[]
  design: SurfaceDesign
  dataset: StudioDatasetSummary
}
export interface StudioGenerateResult {
  surface: string
  id: string
  route: string
  intent: CommunicationIntent
  plan: CommunicationPlan
  design: SurfaceDesign
  stats: Record<string, unknown> | null
  generated_at: string
}
export const studioApi = {
  plan: (body: { prompt: string; dataset_id: string; controls?: StudioControls }) =>
    http.post<StudioPlanResult>('/api/studio/plan', body, { timeout: 60_000 }),
  generate: (body: { prompt: string; dataset_id: string; controls?: StudioControls }) =>
    http.post<StudioGenerateResult>('/api/studio/generate', body, { timeout: 120_000 }),
}

// ── Executive Memo (Phase 19 · multi-surface) ─────────────────────
export interface MemoMetric { label: string; value: string; change: number | null; format: string }
export interface MemoHighlight { title: string; detail: string; severity: string }
export interface MemoRecommendation { title: string; detail: string }
export interface MemoSchema {
  memoId: string
  datasetId: string
  type: 'memo'
  title: string
  subtitle: string
  audience: string | null
  archetype: string
  themeId: string
  accent: string
  generatedAt: string
  summary: string
  metrics: MemoMetric[]
  highlights: MemoHighlight[]
  recommendations: MemoRecommendation[]
  outlook: string | null
  footer: string
  decisionLayer?: import('@/shared/schema_types/decision').DecisionLayerSchema  // Phase 29B.4
  sections?: { title: string; paragraphs: string[] }[]                          // Phase 31.2 S6 — board prose
  wordCount?: number
}
export const memoApi = {
  get: (id: string) => http.get<MemoSchema>(`/api/memo/${id}`),
  list: () => http.get<{ memoId: string; title: string | null; subtitle: string | null; archetype: string | null }[]>('/api/memos'),
  delete: (id: string) => http.delete(`/api/memo/${id}`),
  rename: (id: string, title: string) => http.patch<{ memoId: string; title: string }>(`/api/memo/${id}`, { title }),
  duplicate: (id: string) => http.post<{ memoId: string; title: string }>(`/api/memo/${id}/duplicate`),
}

// ── Workspace (Phase 25) ──────────────────────────────────────────────────────
export interface WorkspaceArtifact {
  id: string
  type: 'dashboard' | 'presentation' | 'memo' | 'session'
  title: string
  description: string | null
  route: string
  verbosity: string | null
  // `updatedAt` (ISO timestamp) is always present — file mtime for dashboard/presentation/memo,
  // session.updated_at for sessions — so the workspace can sort by Latest/Oldest uniformly.
  meta: Record<string, unknown> & { updatedAt?: string | null }
}

export const workspaceApi = {
  artifacts: (params?: { type?: string; search?: string }) =>
    http.get<{ artifacts: WorkspaceArtifact[]; total: number }>('/api/workspace/artifacts', { params }),
  cleanup: (days = 30) =>
    http.post<{ orphaned_removed: string[]; total_removed: number }>(
      `/api/workspace/cleanup?days=${days}`),
  // Per-type CRUD
  deleteDashboard: (id: string) => http.delete<{ deleted: string }>(`/api/dashboard/${id}`),
  renameDashboard: (id: string, title: string) => http.patch<{ dashboardId: string; title: string }>(`/api/dashboard/${id}`, { title }),
  duplicateDashboard: (id: string) => http.post<{ dashboardId: string; title: string }>(`/api/dashboard/${id}/duplicate`),
  deletePresentation: (id: string) => http.delete<{ deleted: string }>(`/api/presentation/${id}`),
  renamePresentation: (id: string, title: string) => http.patch<{ presentationId: string; title: string }>(`/api/presentation/${id}`, { title }),
  duplicatePresentation: (id: string) => http.post<{ presentationId: string; title: string }>(`/api/presentation/${id}/duplicate`),
  deleteMemo: (id: string) => http.delete<{ deleted: string }>(`/api/memo/${id}`),
  renameMemo: (id: string, title: string) => http.patch<{ memoId: string; title: string }>(`/api/memo/${id}`, { title }),
  duplicateMemo: (id: string) => http.post<{ memoId: string; title: string }>(`/api/memo/${id}/duplicate`),
  deleteSession: (id: string) => http.delete<{ deleted: string }>(`/api/studio/session/${id}`),
}

export default http
