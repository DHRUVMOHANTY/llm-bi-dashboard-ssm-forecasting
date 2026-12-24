// Single source of truth for all theme token shapes.
// JSON theme files must satisfy these interfaces (enforced via `satisfies` in registry.ts).

export interface ThemeMeta {
  id: string
  label: string
  description: string
  isDark: boolean
  version: string
  category: 'dashboard' | 'presentation'
}

/** All semantic color tokens — stored as hex in JSON, converted to HSL for Tailwind CSS vars */
export interface ThemeColorTokens {
  background: string
  foreground: string
  card: string
  cardForeground: string
  primary: string
  primaryForeground: string
  secondary: string
  secondaryForeground: string
  muted: string
  mutedForeground: string
  accent: string
  accentForeground: string
  border: string
  input: string
  ring: string
  destructive: string
  success: string
  warning: string
}

/** Full CSS gradient strings — used directly as CSS values */
export interface ThemeGradientTokens {
  hero: string        // full-page background gradient
  card: string        // subtle card surface gradient
  primary: string     // primary CTA gradient
  sidebar: string     // sidebar background gradient
  chartArea: string   // chart canvas area tint
}

/** Glassmorphism tokens — enables consistent frosted-glass components */
export interface ThemeGlassTokens {
  bg: string          // rgba background
  bgHover: string     // rgba background on hover
  border: string      // rgba border
  blur: string        // backdrop-filter blur value e.g. "16px"
  shadow: string      // full box-shadow value
  saturate: string    // backdrop-filter saturate value e.g. "180%"
}

/** Typography tokens — font families and border radius scale */
export interface ThemeTypographyTokens {
  fontSans: string      // UI body font
  fontMono: string      // code / data font
  fontDisplay: string   // large display headings
  fontHeading: string   // slide/presentation headings (may differ from fontDisplay)
  fontBody: string      // slide/presentation body text
  radius: string        // base border radius e.g. "0.5rem"
}

/** Chart rendering tokens — consumed directly by ECharts and chart builders */
export interface ThemeChartTokens {
  palette: string[]     // hex colors, minimum 8 entries for complex charts
  grid: string          // rgba for grid lines
  axis: string          // hex for axis labels
  tooltipBg: string     // rgba for tooltip panel
  tooltipBorder: string // rgba for tooltip border
}

/** PPT/PDF export tokens — consumed by pptxgenjs (Phase 10) */
export interface ThemePptTokens {
  background: string      // hex
  text: string            // hex
  accent: string          // hex primary accent
  accentSecondary: string // hex secondary accent
  fontHeading: string     // font name string for pptxgenjs
  fontBody: string        // font name string for pptxgenjs
}

/** Unified theme token shape — used for both dashboard and presentation themes */
export interface AppTheme {
  meta: ThemeMeta
  color: ThemeColorTokens
  gradient: ThemeGradientTokens
  glass: ThemeGlassTokens
  typography: ThemeTypographyTokens
  chart: ThemeChartTokens
  ppt: ThemePptTokens
}
