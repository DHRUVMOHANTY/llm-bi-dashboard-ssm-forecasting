export type AnalysisStatus = 'running' | 'complete' | 'error'

export interface AnalysisResult {
  analysis_type: string
  prompt: string
  insight: string
  columns_analyzed: string[]
  rows_in_sample: number
  model: string
  device: string
}

export interface Analysis {
  id: string
  dataset_id: string
  analysis_type: string
  prompt: string
  result: AnalysisResult | null
  status: AnalysisStatus
  error_message: string | null
  created_at: string
  completed_at: string | null
}

export interface AnalysisRequest {
  dataset_id: string
  prompt: string
  analysis_type?: string
  sample_rows?: number
}
