// Slide layout definitions — implemented in Phase 9 (presentation engine)
export type SlideLayout =
  | 'title'
  | 'title_content'
  | 'two_column'
  | 'chart_focus'
  | 'kpi_grid'
  | 'narrative'
  | 'closing'

export const SLIDE_LAYOUTS: SlideLayout[] = [
  'title', 'title_content', 'two_column',
  'chart_focus', 'kpi_grid', 'narrative', 'closing',
]
