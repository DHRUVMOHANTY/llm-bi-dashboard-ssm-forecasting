// ── Design System · Typography identities ─────────────────────────────────────────
//
// A font preset is a heading/body PAIRING — a communication identity, like a theme.
// Selecting one overrides the theme's typography across the whole deck (consumed by
// resolveDesignSystem). Stacks fall back gracefully if a web font fails to load.

export interface FontPreset {
  id: string
  label: string
  heading: string
  body: string
}

export const FONT_PRESETS: FontPreset[] = [
  { id: 'modern',    label: 'Modern',    heading: 'Inter, system-ui, sans-serif',            body: 'Inter, system-ui, sans-serif' },
  { id: 'editorial', label: 'Editorial', heading: "'Playfair Display', Georgia, serif",      body: 'Inter, system-ui, sans-serif' },
  { id: 'bold',      label: 'Bold',      heading: "'Poppins', Inter, sans-serif",            body: 'Inter, system-ui, sans-serif' },
  { id: 'geometric', label: 'Geometric', heading: "'Space Grotesk', Inter, sans-serif",      body: 'Inter, system-ui, sans-serif' },
  { id: 'refined',   label: 'Refined',   heading: "'Fraunces', Georgia, serif",              body: 'Inter, system-ui, sans-serif' },
]

const _byId = new Map(FONT_PRESETS.map((p) => [p.id, p]))

export function getFontPreset(id: string | null | undefined): FontPreset | null {
  if (!id) return null
  return _byId.get(id) ?? null
}
