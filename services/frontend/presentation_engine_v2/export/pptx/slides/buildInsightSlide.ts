import type { InsightSlideSchema, InsightSeverity } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { PptxSlide } from '../../utils/types'
import { PPTX_W, PPTX_H, i, pt } from '../../utils/coords'
import { hex, accentGradient } from '../../utils/colors'

const SEV_COLOR: Record<InsightSeverity, string> = {
  positive: '#22c55e',
  negative: '#ef4444',
  warning:  '#f59e0b',
  info:     '#0ea5e9',
}
const SEV_LABEL: Record<InsightSeverity, string> = {
  positive: 'POSITIVE',
  negative: 'CRITICAL',
  warning:  'WARNING',
  info:     'INFO',
}

const PADDING = i(56)

export function buildInsightSlide(
  slide: PptxSlide,
  schema: InsightSlideSchema,
  t: SlideTheme,
  slideNum: number,
  total: number
): void {
  slide.background = { color: hex(t.background) }

  // Top accent bar
  slide.addShape('rect' as never, {
    x: 0, y: 0, w: PPTX_W, h: 0.03,
    fill: accentGradient(t.accent, t.accentSecondary) as never,
    line: { type: 'none' } as never,
  })

  // Title
  slide.addText(schema.title, {
    x: PADDING, y: i(28), w: PPTX_W - 2 * PADDING, h: i(40),
    fontSize: pt(28), fontFace: 'Inter', bold: true,
    color: hex(t.foreground), valign: 'top',
  })

  if (schema.subtitle) {
    slide.addText(schema.subtitle, {
      x: PADDING, y: i(72), w: PPTX_W - 2 * PADDING, h: i(20),
      fontSize: pt(12), fontFace: 'Inter',
      color: hex(t.muted), valign: 'top',
    })
  }

  // 2×2 grid of insight cards
  const insights = schema.insights.slice(0, 4)
  const gapH = i(12)
  const gapV = i(12)
  const cardAreaY = i(100)
  const cardAreaH = PPTX_H - cardAreaY - i(44)
  const cardAreaW = PPTX_W - 2 * PADDING
  const cardW = (cardAreaW - gapH) / 2
  const cardH = (cardAreaH - gapV) / 2

  insights.forEach((insight, idx) => {
    const col = idx % 2
    const row = Math.floor(idx / 2)
    const cx = PADDING + col * (cardW + gapH)
    const cy = cardAreaY + row * (cardH + gapV)
    const sev = insight.severity ?? 'info'
    const sevColor = SEV_COLOR[sev]

    // Card background
    slide.addShape('roundRect' as never, {
      x: cx, y: cy, w: cardW, h: cardH,
      fill: { color: hex(t.surface) } as never,
      line: { color: hex(t.border), width: 0.5 } as never,
      rectRadius: 0.1,
    })

    // Left severity accent bar
    slide.addShape('rect' as never, {
      x: cx, y: cy, w: 0.04, h: cardH,
      fill: { color: hex(sevColor) } as never,
      line: { type: 'none' } as never,
    })

    // Severity badge
    slide.addText(SEV_LABEL[sev], {
      x: cx + i(16), y: cy + i(16), w: cardW - i(24), h: i(14),
      fontSize: 8, fontFace: 'Inter', bold: true,
      color: hex(sevColor), charSpacing: 1, valign: 'top',
    })

    // Insight text
    slide.addText(insight.text, {
      x: cx + i(16), y: cy + i(34), w: cardW - i(24), h: cardH - i(60),
      fontSize: pt(13), fontFace: 'Inter',
      color: hex(t.foreground), lineSpacingMultiple: 1.4, valign: 'top',
    })

    // Tags
    if (insight.tags && insight.tags.length > 0) {
      slide.addText(insight.tags.map(tg => `#${tg}`).join('  '), {
        x: cx + i(16), y: cy + cardH - i(24), w: cardW - i(24), h: i(20),
        fontSize: 8, fontFace: 'Inter',
        color: hex(t.muted), valign: 'middle',
      })
    }
  })

  // Footer
  slide.addText(`${slideNum} / ${total}`, {
    x: PPTX_W - i(120), y: PPTX_H - i(32), w: i(100), h: i(20),
    fontSize: pt(10), fontFace: 'Inter',
    color: hex(t.muted), align: 'right', valign: 'middle',
  })
}
