import type { AppTheme } from './schema'

const STYLE_ID = 'aibi-theme-vars'

// Converts #rrggbb to "H S% L%" for Tailwind CSS variable format.
// Tailwind expects: background-color: hsl(var(--background)) where --background = "222 47% 7%"
export function hexToHsl(hex: string): string {
  const h = hex.replace('#', '')
  const r = parseInt(h.substring(0, 2), 16) / 255
  const g = parseInt(h.substring(2, 4), 16) / 255
  const b = parseInt(h.substring(4, 6), 16) / 255

  const max = Math.max(r, g, b)
  const min = Math.min(r, g, b)
  const delta = max - min
  const l = (max + min) / 2

  if (delta === 0) return `0 0% ${Math.round(l * 100)}%`

  const s = l > 0.5 ? delta / (2 - max - min) : delta / (max + min)

  let hue = 0
  if (max === r) hue = ((g - b) / delta + (g < b ? 6 : 0)) / 6
  else if (max === g) hue = ((b - r) / delta + 2) / 6
  else hue = ((r - g) / delta + 4) / 6

  return `${Math.round(hue * 360)} ${Math.round(s * 100)}% ${Math.round(l * 100)}%`
}

// Safe push — skips undefined values so optional fields added in future don't inject garbage CSS.
function push(lines: string[], cssVar: string, value: string | undefined): void {
  if (value !== undefined && value !== null) lines.push(`${cssVar}: ${value};`)
}

function pushHex(lines: string[], cssVar: string, hex: string | undefined): void {
  if (hex !== undefined && hex !== null) {
    lines.push(`${cssVar}: ${hexToHsl(hex)};`)
    lines.push(`${cssVar}-hex: ${hex};`)
  }
}

function buildCSSVars(theme: AppTheme): string {
  const lines: string[] = []

  // ── Semantic color tokens (HSL for Tailwind + raw hex for JS consumers) ──
  const colorEntries: [keyof AppTheme['color'], string][] = [
    ['background', '--background'],
    ['foreground', '--foreground'],
    ['card', '--card'],
    ['cardForeground', '--card-foreground'],
    ['primary', '--primary'],
    ['primaryForeground', '--primary-foreground'],
    ['secondary', '--secondary'],
    ['secondaryForeground', '--secondary-foreground'],
    ['muted', '--muted'],
    ['mutedForeground', '--muted-foreground'],
    ['accent', '--accent'],
    ['accentForeground', '--accent-foreground'],
    ['border', '--border'],
    ['input', '--input'],
    ['ring', '--ring'],
    ['destructive', '--destructive'],
    ['success', '--success'],
    ['warning', '--warning'],
  ]

  for (const [key, cssVar] of colorEntries) {
    pushHex(lines, cssVar, theme.color[key])
  }

  // ── Chart series colors — array length is dynamic, no upper limit ──
  theme.chart.palette.forEach((hex, i) => {
    pushHex(lines, `--chart-${i + 1}`, hex)
  })

  // ── Gradient tokens ──
  push(lines, '--gradient-hero', theme.gradient.hero)
  push(lines, '--gradient-card', theme.gradient.card)
  push(lines, '--gradient-primary', theme.gradient.primary)
  push(lines, '--gradient-sidebar', theme.gradient.sidebar)
  push(lines, '--gradient-chart-area', theme.gradient.chartArea)

  // ── Glassmorphism tokens ──
  push(lines, '--glass-bg', theme.glass.bg)
  push(lines, '--glass-bg-hover', theme.glass.bgHover)
  push(lines, '--glass-border', theme.glass.border)
  push(lines, '--glass-blur', theme.glass.blur)
  push(lines, '--glass-shadow', theme.glass.shadow)
  push(lines, '--glass-saturate', theme.glass.saturate)

  // ── Typography tokens ──
  if (theme.typography.fontSans) push(lines, '--font-sans', `'${theme.typography.fontSans}', system-ui, sans-serif`)
  if (theme.typography.fontMono) push(lines, '--font-mono', `'${theme.typography.fontMono}', ui-monospace, monospace`)
  if (theme.typography.fontDisplay) push(lines, '--font-display', `'${theme.typography.fontDisplay}', system-ui, sans-serif`)
  push(lines, '--radius', theme.typography.radius)

  // ── Chart render tokens ──
  push(lines, '--chart-grid', theme.chart.grid)
  push(lines, '--chart-axis', theme.chart.axis)
  push(lines, '--chart-tooltip-bg', theme.chart.tooltipBg)
  push(lines, '--chart-tooltip-border', theme.chart.tooltipBorder)

  return lines.join('\n  ')
}

export class ThemeLoader {
  /** Inject a theme's full token set as CSS custom properties on :root */
  static inject(theme: AppTheme): void {
    if (typeof document === 'undefined') return

    let style = document.getElementById(STYLE_ID) as HTMLStyleElement | null
    if (!style) {
      style = document.createElement('style')
      style.id = STYLE_ID
      document.head.appendChild(style)
    }

    style.textContent = `:root {\n  ${buildCSSVars(theme)}\n}`
  }

  /** Remove the injected theme style element */
  static eject(): void {
    if (typeof document === 'undefined') return
    document.getElementById(STYLE_ID)?.remove()
  }

  /**
   * Load and validate a theme from an arbitrary JSON object.
   * Use for user-uploaded custom themes or runtime theme fetching.
   * Throws if required keys are missing.
   */
  static loadFromJson(json: unknown): AppTheme {
    if (typeof json !== 'object' || json === null) {
      throw new Error('Theme must be a JSON object')
    }

    const t = json as Record<string, unknown>
    const required = ['meta', 'color', 'gradient', 'glass', 'typography', 'chart', 'ppt'] as const

    for (const key of required) {
      if (!(key in t) || typeof t[key] !== 'object') {
        throw new Error(`Theme missing required section: "${key}"`)
      }
    }

    return json as AppTheme
  }
}
