import axios from 'axios'

const http = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL ?? 'http://127.0.0.1:8000',
  headers: { 'Content-Type': 'application/json' },
  timeout: 120_000,
})

// ── Connection config (mirrors backend ConnectionConfig) ──────────────────────
export type SourceKind =
  | 'postgresql' | 'mysql' | 'sqlite' | 'snowflake'
  | 'bigquery' | 'redshift' | 'csv' | 'excel'

export interface ConnectionConfig {
  kind: SourceKind
  display_name?: string | null
  dsn?: string | null
  host?: string | null
  port?: number | null
  database?: string | null
  username?: string | null
  password?: string | null
  file_path?: string | null
  include_schemas?: string[] | null
}

// ── Semantic model shapes (subset the UI renders) ─────────────────────────────
export interface Measure {
  name: string
  aggregation: string
  metric_type: 'additive' | 'semi_additive' | 'non_additive' | 'derived'
  format_hint: string
  expression?: string | null
  depends_on?: string[]
}
export interface Dimension { name: string; kind: string; cardinality?: number | null }
export interface TimeDimension { name: string; grain?: string | null }
export interface Entity {
  name: string
  table: string
  role: string
  grain: string
  primary_key: string[]
  measures: Measure[]
  dimensions: Dimension[]
  time_dimension?: TimeDimension | null
  row_count?: number | null
}
export interface EntityRelationship {
  from_entity: string; to_entity: string
  from_column: string; to_column: string
  cardinality: string; is_active: boolean
}
export interface Hierarchy { name: string; kind: string; levels: string[] }
export interface SemanticModel {
  name: string
  entities: Entity[]
  relationships: EntityRelationship[]
  hierarchies: Hierarchy[]
  derived_metrics: Measure[]
}

export interface SemanticEntities {
  source_name: string
  entities: string[]
  measures: string[]
  ratios: string[]
  dimensions: string[]
  time_dimension?: string | null
  forecastable: boolean
}

export interface SemanticFocus {
  measures: string[]
  dimensions: string[]
  entities: string[]
  time_grain?: string | null
  matched: Record<string, string>
}

export interface SemanticPlan {
  intent: Record<string, unknown>
  focus: SemanticFocus
  surface: string
  verbosity: string
  theme: string | null
  archetype: string | null
  time_grain: string | null
  source: string
}

export interface SemanticGenerateResult {
  surface: string
  id: string
  route: string
  focus: SemanticFocus
  theme: string | null
}

// ── Conversational studio (Phase 21) ──────────────────────────────────────────
export interface StudioArtifact {
  kind: string; id: string; route: string; title: string; created_turn: number
}
export interface StudioTurn {
  index: number; role: string; text: string
  action?: string | null; reply?: string | null; artifact_id?: string | null
}
export interface WorkingPlan {
  surface: string; focus_measures: string[]; focus_dimensions: string[]
  verbosity: string; theme?: string | null; archetype?: string | null; time_grain: string
}
export interface StudioSessionState {
  id: string; source_name: string; working_plan: WorkingPlan
  artifacts: StudioArtifact[]; active_artifact_id?: string | null; turns: StudioTurn[]
  measures: string[]; ratios: string[]; dimensions: string[]
  time_dimension?: string | null; forecastable: boolean
  edit_counts: Record<string, number>
}

// ── Smart KPI Recommendation Panel ─────────────────────────────────────────────
export interface RecommendedKpi {
  rank: number; name: string; class: string; confidence: number
  reasons: string[]; hasForecast: boolean; driverCount: number
}
export interface ForecastCandidate { name: string }
export interface SuggestedDriver { name: string; metric: string; direction: string }
export interface BusinessObjective { name: string; primaryKpis: string[]; source: string }
export interface DatasetSummary {
  domain: string | null; metricCount: number; dimensionCount: number
  timeGrain: string | null; forecastSupported: boolean
}
export interface RecommendationPanelData {
  available: boolean
  datasetSummary: DatasetSummary
  recommendedKpis: RecommendedKpi[]
  forecastCandidates: ForecastCandidate[]
  suggestedDrivers: SuggestedDriver[]
  businessObjectives: BusinessObjective[]
  supportingMetrics: string[]
}

export const studioApi = {
  create: (config: ConnectionConfig, message?: string) =>
    http.post<{ session: StudioSessionState; reply: StudioTurn | null }>(
      '/api/studio/session', { config, message }),
  get: (id: string) => http.get<{ session: StudioSessionState }>(`/api/studio/session/${id}`),
  recommendations: (id: string) =>
    http.get<RecommendationPanelData>(`/api/studio/session/${id}/recommendations`, { timeout: 60_000 }),
  /** Same panel, BEFORE a session exists — the compose screen selects a source first. */
  previewRecommendations: (payload: { dataset_id?: string; config?: ConnectionConfig }) =>
    http.post<RecommendationPanelData>('/api/studio/session/recommendations', payload, { timeout: 60_000 }),
  message: (id: string, text: string) =>
    http.post(`/api/studio/session/${id}/message`, { text }, { timeout: 150_000 }),
  reset: (id: string) =>
    http.post<{ session: StudioSessionState }>(`/api/studio/session/${id}/reset`),
  sessions: () => http.get<{ sessions: StudioSessionSummary[] }>('/api/studio/session'),
  fromDataset: (datasetId: string) =>
    http.post<{ session: StudioSessionState }>(`/api/studio/session/from-dataset/${datasetId}`),
  /** Fire-and-forget: pre-warm the analytics cache when the user selects a source. */
  warm: (payload: { dataset_id?: string; config?: ConnectionConfig }) =>
    http.post<{ ok: boolean }>('/api/studio/session/warm', payload, { timeout: 30_000 }),
}

export interface SessionArtifactRef {
  id: string
  kind: string
  route: string
  title: string
}

// A workspace session, summarised for the Workspace Library cards (Phase 24 S3).
export interface StudioSessionSummary {
  id: string
  source_name: string
  turns: number
  artifacts: number
  artifact_list: SessionArtifactRef[]
  surfaces: string[]
  updated_at: string
  title: string
}

// ── API ───────────────────────────────────────────────────────────────────────
export const connectorsApi = {
  kinds: () => http.get<{ kinds: string[] }>('/api/connectors/kinds'),
  test: (config: ConnectionConfig) =>
    http.post<{ ok: boolean; kind: string; error?: string }>('/api/connectors/test', config),
  model: (config: ConnectionConfig) =>
    http.post<SemanticModel>('/api/connectors/model', config),
  entities: (config: ConnectionConfig) =>
    http.post<SemanticEntities>('/api/studio/semantic/entities', config),
  plan: (config: ConnectionConfig, prompt: string) =>
    http.post<SemanticPlan>('/api/studio/semantic/plan', { config, prompt }),
  generate: (config: ConnectionConfig, prompt: string) =>
    http.post<SemanticGenerateResult>('/api/studio/semantic/generate', { config, prompt }),
}
