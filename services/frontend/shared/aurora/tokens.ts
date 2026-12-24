// ── Aurora Design Language V5 · tokens ───────────────────────────────────────────
// The shared spine for the dual-signature system. APP = light-ink (work surfaces),
// STAGE = dark-cinematic (presentation). Both share type, spacing, the ONE accent,
// and the data-semantic colors — that is what makes them feel like one product.
//
// These are explicit values so the /aurora showcase previews the TRUE Aurora look
// regardless of the current global theme. The later "global token flip" step maps the
// app's CSS variables onto these; nothing here touches the frozen backend or schemas.

export type Register = 'app' | 'stage'

export interface AuroraRamp {
  paper: string      // canvas
  surface: string    // cards
  ink900: string     // headings, focal numbers
  ink700: string     // body
  ink500: string     // secondary (>=4.5:1 on canvas)
  ink300: string     // muted / axis
  hairline: string   // the one divider
  accent: string     // Aurora Teal — the single accent (<=10% of a screen)
  accentSoft: string // tint for emphasis only
}

// Data semantics — the ONLY colors beyond ink + accent. Appear only on true state.
export const DATA = {
  positive: '#15803D',
  negative: '#B42318',
  caution: '#B45309',
} as const

export const APP: AuroraRamp = {
  paper: '#FCFCFB',
  surface: '#FFFFFF',
  ink900: '#0B1220',
  ink700: '#2A3441',
  ink500: '#586173',
  ink300: '#9AA3B2',
  hairline: '#E7E9EC',
  accent: '#0C5B52',          // deep petrol-teal, the deliberate anti-indigo
  accentSoft: 'rgba(12,91,82,0.10)',
}

export const STAGE: AuroraRamp = {
  paper: '#0B0E14',
  surface: '#12161F',
  ink900: '#F4F7FA',
  ink700: '#C7CFDA',
  ink500: '#8A94A6',
  ink300: '#5A6473',
  hairline: 'rgba(255,255,255,0.10)',
  accent: '#3FB8A6',          // same hue, lifted for dark legibility
  accentSoft: 'rgba(63,184,166,0.14)',
}

export const ramp = (r: Register): AuroraRamp => (r === 'stage' ? STAGE : APP)

// Type voices (families already loaded by the app).
export const FONT = {
  display: "'Fraunces', Georgia, serif",   // editorial authority
  ui: "var(--font-sans, 'Inter', system-ui, sans-serif)",
  num: "var(--font-mono, 'JetBrains Mono', ui-monospace, monospace)", // tabular numerics
}

// 4px spacing grid + radius + the minor-third type scale (px).
export const SPACE = [4, 8, 12, 16, 24, 32, 48, 64] as const
export const RADIUS = { tag: 999, control: 8, card: 12 } as const
export const TYPE = [11, 12, 13, 15, 18, 22, 28, 36, 48, 64] as const
