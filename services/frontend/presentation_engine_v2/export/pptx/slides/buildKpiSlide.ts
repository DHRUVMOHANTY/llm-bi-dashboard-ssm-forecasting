import type { KpiSlideSchema, SlideTrend } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { PptxSlide } from '../../utils/types'
import { PPTX_W, PPTX_H, i, pt } from '../../utils/coords'
import { hex, accentGradient } from '../../utils/colors'

const TREND_COLOR: Record<SlideTrend, string> = {
  positive: '#22c55e',
  negative: '#ef4444',
  neutral: '#94a3b8',
}
const TREND_SYMBOL: Record<SlideTrend, string> = {
  positive: '↑',
  negative: '↓',
  neutral: '→',
}

export function buildKpiSlide(
  slide: PptxSlide,
  schema: KpiSlideSchema,
  t: SlideTheme,
  slideNum: number,
  total: number
): void {
  slide.background = { color: hex(t.background) }

  // Top accent gradient bar
  slide.addShape('rect' as never, {
    x: 0, y: 0, w: PPTX_W, h: 0.03,
    fill: accentGradient(t.accent, t.accentSecondary) as never,
    line: { type: 'none' } as never,
  })

  // Slide title
  slide.addText(schema.title, {
    x: i(64), y: i(36), w: PPTX_W - i(128), h: i(42),
    fontSize: pt(28),
    fontFace: 'Inter',
    bold: true,
    color: hex(t.foreground),
    valign: 'top',
  })

  if (schema.subtitle) {
    slide.addText(schema.subtitle, {
      x: i(64), y: i(84), w: PPTX_W - i(128), h: i(24),
      fontSize: pt(13),
      fontFace: 'Inter',
      color: hex(t.muted),
      valign: 'top',
    })
  }

  // KPI cards — evenly distributed across the width
  const kpis = schema.kpis.slice(0, 4)
  const totalGap = i(16) * (kpis.length - 1)
  const padding = i(64)
  const cardW = (PPTX_W - 2 * padding - totalGap) / kpis.length
  const cardY = i(120)
  const cardH = PPTX_H - cardY - i(56)

  kpis.forEach((kpi, idx) => {
    const cardX = padding + idx * (cardW + i(16))
    const trend = kpi.trend ?? 'neutral'
    const trendColor = TREND_COLOR[trend]

    // Card background
    slide.addShape('roundRect' as never, {
      x: cardX, y: cardY, w: cardW, h: cardH,
      fill: { color: hex(t.surface) } as never,
      line: { color: hex(t.border), width: 0.5 } as never,
      rectRadius: 0.1,
    })

    // Top trend-color accent border
    slide.addShape('rect' as never, {
      x: cardX, y: cardY, w: cardW, h: 0.03,
      fill: { color: hex(trendColor) } as never,
      line: { type: 'none' } as never,
    })

    const innerX = cardX + i(24)
    const innerW = cardW - i(48)
    let ty = cardY + i(24)

    // Label
    slide.addText(kpi.label.toUpperCase(), {
      x: innerX, y: ty, w: innerW, h: i(16),
      fontSize: 8,
      fontFace: 'Inter',
      bold: true,
      color: hex(t.muted),
      charSpacing: 1,
      valign: 'top',
    })
    ty += i(22)

    // Value
    slide.addText(kpi.value, {
      x: innerX, y: ty, w: innerW, h: i(44),
      fontSize: pt(32),
      fontFace: 'Inter',
      bold: true,
      color: hex(t.foreground),
      charSpacing: -0.5,
      valign: 'top',
    })
    ty += i(48)

    // Trend badge
    if (kpi.changePercent !== undefined) {
      const sign = kpi.changePercent >= 0 ? '+' : ''
      slide.addText(`${TREND_SYMBOL[trend]} ${sign}${Math.abs(kpi.changePercent).toFixed(1)}%`, {
        x: innerX, y: ty, w: innerW, h: i(22),
        fontSize: pt(12),
        fontFace: 'Inter',
        bold: true,
        color: hex(trendColor),
        valign: 'top',
      })
      ty += i(28)
    }

    // Context
    if (kpi.context) {
      slide.addText(kpi.context, {
        x: innerX, y: ty, w: innerW, h: i(20),
        fontSize: pt(11),
        fontFace: 'Inter',
        color: hex(t.muted),
        valign: 'top',
      })
    }
  })

  // Footer slide counter
  slide.addText(`${slideNum} / ${total}`, {
    x: PPTX_W - i(120), y: PPTX_H - i(36), w: i(100), h: i(24),
    fontSize: pt(10),
    fontFace: 'Inter',
    color: hex(t.muted),
    align: 'right',
    valign: 'middle',
  })
}
