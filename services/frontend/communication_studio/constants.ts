// ── Communication Studio · option vocabularies + copy ─────────────────────────────
// Mirrors the backend intent_engine enums. Labels/descriptions power the right-panel
// semantic controls and the example-prompt gallery.

export interface Opt { value: string; label: string; hint?: string }

export const SURFACE_OPTS: Opt[] = [
  { value: 'presentation', label: 'Presentation', hint: 'A paced, narrated deck' },
  { value: 'dashboard', label: 'Dashboard', hint: 'An interactive analytical surface' },
  { value: 'memo', label: 'Memo', hint: 'A one-page executive brief' },
]

// 'auto' = let the data/narrative planner decide (archetype override cleared).
export const ARCHETYPE_OPTS: Opt[] = [
  { value: 'auto', label: 'Auto', hint: 'Let the data decide' },
  { value: 'growth_story', label: 'Growth', hint: 'Momentum is the headline' },
  { value: 'risk_alert', label: 'Risk', hint: 'What needs attention' },
  { value: 'turnaround', label: 'Turnaround', hint: 'A mixed picture' },
  { value: 'opportunity', label: 'Opportunity', hint: 'Where the upside is' },
  { value: 'steady_state', label: 'Steady', hint: 'Holding steady' },
]

export const DENSITY_OPTS: Opt[] = [
  { value: 'minimal', label: 'Minimal', hint: 'Snapshot' },
  { value: 'medium', label: 'Medium', hint: 'Balanced' },
  { value: 'detailed', label: 'Detailed', hint: 'In-depth' },
]

// 'auto' = let the data/narrative planner pick the theme; otherwise an explicit override.
export const THEME_OPTS: Opt[] = [
  { value: 'auto', label: 'Auto', hint: 'Picked from the data' },
  { value: 'boardroom_light', label: 'Boardroom Light', hint: 'Warm paper · ink · teal — board/McKinsey' },
  { value: 'investor_pitch', label: 'Investor Pitch' },
  { value: 'executive_dark', label: 'Executive Dark' },
  { value: 'luxury_corporate', label: 'Luxury Corporate' },
  { value: 'canva_creative', label: 'Creative' },
]

export const EXAMPLE_PROMPTS: string[] = [
  'Create an investor-ready growth presentation focused on profitability efficiency and APAC expansion.',
  'Build an executive operations dashboard focused on supply chain risks and forecasting.',
  'Compact executive finance dashboard for quarterly board review.',
  'A detailed analytical deck on revenue growth and regional performance.',
]

export interface Example { tag: string; text: string; icon: 'growth' | 'risk' | 'board' | 'analysis' }

export const EXAMPLES: Example[] = [
  { tag: 'Investor · Growth', icon: 'growth',
    text: 'Create an investor-ready growth presentation focused on profitability efficiency and APAC expansion.' },
  { tag: 'Operations · Risk', icon: 'risk',
    text: 'Build an executive operations dashboard focused on supply chain risks and forecasting.' },
  { tag: 'Board · Compact', icon: 'board',
    text: 'Compact executive finance dashboard for quarterly board review.' },
  { tag: 'Analytical · Deep', icon: 'analysis',
    text: 'A detailed analytical deck on revenue growth and regional performance.' },
]

// ── Business Questions (Phase 23 S5) ──────────────────────────────────────────
// Replace raw-metric chips ("Unit Price", "Record Count") with named business
// goals. Clicking one sets a complete, business-friendly prompt.
export type BQIcon = 'growth' | 'customer' | 'regional' | 'product' | 'forecast' | 'risk' | 'opportunity'

export interface BusinessQuestion {
  id: string
  label: string    // short label shown on the chip / card
  prompt: string   // full prompt inserted into the composer
  icon: BQIcon
  surface: 'dashboard' | 'presentation'
}

export const BUSINESS_QUESTIONS: BusinessQuestion[] = [
  {
    id: 'revenue_growth',
    label: 'Revenue Growth Analysis',
    prompt: 'Executive dashboard on revenue growth trends, monthly performance and regional breakdown.',
    icon: 'growth',
    surface: 'dashboard',
  },
  {
    id: 'customer_contribution',
    label: 'Customer Contribution',
    prompt: 'Dashboard showing customer count, top customer segments and their revenue contribution.',
    icon: 'customer',
    surface: 'dashboard',
  },
  {
    id: 'regional_performance',
    label: 'Regional Performance',
    prompt: 'Board presentation on revenue and order performance broken down by region and country.',
    icon: 'regional',
    surface: 'presentation',
  },
  {
    id: 'product_performance',
    label: 'Product Performance',
    prompt: 'Dashboard on top products by revenue, product category breakdown and inventory levels.',
    icon: 'product',
    surface: 'dashboard',
  },
  {
    id: 'demand_forecasting',
    label: 'Demand Forecasting',
    prompt: 'Executive dashboard with revenue forecast, demand trends and projected growth over the next quarter.',
    icon: 'forecast',
    surface: 'dashboard',
  },
  {
    id: 'executive_risk',
    label: 'Executive Risk Review',
    prompt: 'Risk-focused board presentation highlighting performance gaps, margin pressure and areas needing immediate attention.',
    icon: 'risk',
    surface: 'presentation',
  },
  {
    id: 'opportunity_discovery',
    label: 'Opportunity Discovery',
    prompt: 'Opportunity dashboard showing top growth segments, high-potential products and untapped market areas.',
    icon: 'opportunity',
    surface: 'dashboard',
  },
]

// The deterministic pipeline stages — shown animating during generation so the user
// feels they're directing an analytical system, not waiting on a black box.
export const PIPELINE_STAGES = [
  'Reading communication intent',
  'Planning the narrative arc',
  'Prioritising findings & KPIs',
  'Composing the visual system',
  'Generating the surface',
]

// ── Refinement loop ────────────────────────────────────────────────────────────
// Each refinement is a DETERMINISTIC adjustment to the controls (+ optional prompt
// suffix). Applying one re-plans and regenerates through the same pipeline — it never
// edits the rendered surface directly. `surfaces` limits a refinement to a surface type.
export interface Refinement {
  id: string
  label: string
  icon: 'layers' | 'minimize' | 'shield' | 'trending' | 'lineChart' | 'dashboard' | 'deck' | 'memo'
  patch: Record<string, string>
  promptSuffix?: string
  surfaces?: string[]
}

export const REFINEMENTS: Refinement[] = [
  { id: 'detail', label: 'More detail', icon: 'layers', patch: { density: 'detailed' } },
  { id: 'simplify', label: 'Simplify', icon: 'minimize', patch: { density: 'minimal' } },
  { id: 'risks', label: 'Focus on risks', icon: 'shield', patch: { archetype: 'risk_alert' }, surfaces: ['presentation', 'memo'] },
  { id: 'growth', label: 'Focus on growth', icon: 'trending', patch: { archetype: 'growth_story' }, surfaces: ['presentation', 'memo'] },
  { id: 'forecast', label: 'Add forecasting', icon: 'lineChart', patch: { density: 'detailed' }, promptSuffix: ' with forecasting' },
  { id: 'toMemo', label: 'Rebuild as memo', icon: 'memo', patch: { surface: 'memo' }, surfaces: ['presentation', 'dashboard'] },
  { id: 'toDashboard', label: 'Rebuild as dashboard', icon: 'dashboard', patch: { surface: 'dashboard' }, surfaces: ['presentation', 'memo'] },
  { id: 'toDeck', label: 'Rebuild as presentation', icon: 'deck', patch: { surface: 'presentation' }, surfaces: ['dashboard', 'memo'] },
]

// Accent per archetype — used for the intent chips + storytelling meter.
export const ARCHETYPE_ACCENT: Record<string, string> = {
  growth_story: '#34d399',
  risk_alert: '#f87171',
  turnaround: '#fbbf24',
  opportunity: '#60a5fa',
  steady_state: '#a78bfa',
}
