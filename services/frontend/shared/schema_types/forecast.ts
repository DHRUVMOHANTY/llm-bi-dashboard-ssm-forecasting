export type ForecastStatus = 'running' | 'complete' | 'error'
export type ForecastModel = 'mamba' | 'statistical'

// ── Widget forecast (stateless — no dataset_id required) ─────────────────────

export interface WidgetForecastRequest {
  time_series: number[]
  horizon: number
  target_column: string
  model_type?: ForecastModel
}

export interface WidgetForecastResponse {
  forecast: number[]
  lower: number[]
  upper: number[]
  model: string
  horizon: number
  input_length: number
  train_loss: number | null
  mamba_available: boolean
}

export interface ForecastResult {
  model: string
  forecast: number[]
  confidence_lower: number[]
  confidence_upper: number[]
  input_length: number
  horizon: number
  train_loss: number
  mamba_available: boolean
  target_column: string
}

export interface Forecast {
  id: string
  dataset_id: string
  target_column: string
  date_column: string | null
  horizon: number
  model_type: string
  result: ForecastResult | null
  status: ForecastStatus
  created_at: string
  completed_at: string | null
}

export interface ForecastRequest {
  dataset_id: string
  target_column: string
  date_column?: string
  horizon?: number
  model_type?: ForecastModel
}
