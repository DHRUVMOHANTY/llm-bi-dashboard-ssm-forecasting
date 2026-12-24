import type { DashboardSchema } from './dashboard'

export interface GenerateRequest {
  dataset_id: string
  user_intent?: string
  verbosity?: 'minimal' | 'medium' | 'detailed'
  theme?: string
}

export interface GenerationStats {
  prompts_fired: number
  prompts_succeeded: number
  prompts_failed: number
  transformer_available: boolean
  fallback_used: boolean
  generation_time_s: number
}

export interface GeneratedDashboardResponse {
  dashboardId: string
  dataset_id: string
  generated_at: string
  schema: DashboardSchema
  stats: GenerationStats
}

export interface GeneratedPresentationResponse {
  presentationId: string
  dataset_id: string
  generated_at: string
  schema: Record<string, unknown>
  stats: GenerationStats
}
