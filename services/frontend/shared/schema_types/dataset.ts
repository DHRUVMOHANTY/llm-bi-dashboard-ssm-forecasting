export type ColumnDtype = 'numeric' | 'temporal' | 'categorical'

export interface ColumnMetadata {
  name: string
  dtype: ColumnDtype
  null_count: number
  unique_count: number
  sample_values: (string | number)[]
  min?: number
  max?: number
  mean?: number
}

export type DatasetStatus = 'uploading' | 'ready' | 'error'
export type FileType = 'csv' | 'excel' | 'json'

export interface Dataset {
  id: string
  name: string
  original_filename: string
  file_type: FileType
  row_count: number
  column_count: number
  columns_metadata: ColumnMetadata[]
  status: DatasetStatus
  created_at: string
}

export interface DatasetPreview {
  columns: string[]
  rows: Record<string, unknown>[]
  total_rows: number
  column_classification: Record<string, string>
  forecast_candidates: string[]
  date_column: string | null
}
