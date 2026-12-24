// Structured analytical intent — NOT freeform chat. Every user utterance compiles
// to one of these bounded actions over the live runtime.

export type IntentAction =
  | 'filter'        // narrow to dimension value(s) / numeric range
  | 'compare'       // multiselect ≥2 values of one dimension
  | 'drilldown'     // focus on a single value
  | 'clear'         // reset all, or remove one field
  | 'cognition'     // switch narrative detail level
  | 'archetype'     // force the narrative frame
  | 'focus'         // scroll/attention to a widget group
  | 'explain'       // answer "why did this change?" inline
  | 'unknown'

export type CognitionMode = 'minimal' | 'medium' | 'detailed'
export type FocusTarget = 'forecast' | 'recommendations' | 'insights' | 'kpis'
export type ExplainTarget = 'archetype' | 'forecast' | 'recommendations' | 'selection'

export interface IntentRange {
  field: string
  min?: number
  max?: number
}

export interface ParsedIntent {
  action: IntentAction
  field?: string            // dimension field for filter/compare/drilldown/clear
  values?: string[]         // matched option values
  range?: IntentRange       // numeric range (slider)
  measure?: string          // referenced measure column
  mode?: CognitionMode
  archetype?: string
  focus?: FocusTarget
  explainTarget?: ExplainTarget
  raw: string
  confidence: number        // 0..1 — how much of the utterance we resolved
  description: string       // human "interpreted as" label
}

// The bounded vocabulary, derived from the live dashboard schema.
export interface DashboardContext {
  fields: { field: string; label: string; options: string[] }[]   // dropdown/multiselect
  ranges: { field: string; label: string; min?: number; max?: number }[]  // slider
  measures: string[]
  dateField?: string
  hasForecast: boolean
  currentMode: CognitionMode
}

export interface Suggestion {
  id: string
  label: string
  hint?: string
  intent: ParsedIntent
}
