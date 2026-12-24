import type { ForecastSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { ChartThemeTokens } from '@/dashboard_v2/charts'
import type { PptxSlide } from '../../utils/types'
import { buildForecastOption } from '@/dashboard_v2/charts'
import { PPTX_W, PPTX_H, i, pt } from '../../utils/coords'
import { hex, accentGradient } from '../../utils/colors'
import { renderChartToBase64 } from '../chartRenderer'

const PADDING = i(56)

export async function buildForecastSlide(
  slide: PptxSlide,
  schema: ForecastSlideSchema,
  t: SlideTheme,
  slideNum: number,
  total: number
): Promise<void> {
  slide.background = { color: hex(t.background) }

  // Top accent bar
  slide.addShape('rect' as never, {
    x: 0, y: 0, w: PPTX_W, h: 0.03,
    fill: accentGradient(t.accent, t.accentSecondary) as never,
    line: { type: 'none' } as never,
  })

  // Header section
  slide.addText(schema.title, {
    x: PADDING, y: i(28), w: PPTX_W - 2 * PADDING, h: i(40),
    fontSize: pt(26), fontFace: 'Inter', bold: true,
    color: hex(t.foreground), valign: 'top',
  })

  if (schema.subtitle) {
    slide.addText(schema.subtitle, {
      x: PADDING, y: i(72), w: PPTX_W - 2 * PADDING, h: i(20),
      fontSize: pt(12), fontFace: 'Inter',
      color: hex(t.muted), valign: 'top',
    })
  }

  // Model / forecastDays / CI badges
  const badges: string[] = []
  if (schema.model)         badges.push(schema.model.toUpperCase())
  if (schema.forecastDays)  badges.push(`${schema.forecastDays}D FORECAST`)
  if (schema.confidenceInterval) badges.push('95% CI')

  if (badges.length > 0) {
    slide.addText(badges.join('  ·  '), {
      x: PADDING, y: i(96), w: PPTX_W - 2 * PADDING, h: i(18),
      fontSize: 8, fontFace: 'Inter', bold: true,
      color: hex(t.accent), charSpacing: 1, valign: 'top',
    })
  }

  const data = schema.computedData
  const chartY = i(120)
  const summaryH = schema.summary ? i(72) : 0
  const chartH = PPTX_H - chartY - summaryH - i(44)
  const chartW = PPTX_W - 2 * PADDING

  // Chart panel
  slide.addShape('roundRect' as never, {
    x: PADDING, y: chartY, w: chartW, h: chartH,
    fill: { color: hex(t.surface) } as never,
    line: { color: hex(t.border), width: 0.5 } as never,
    rectRadius: 0.1,
  })

  if (data) {
    const tokens: ChartThemeTokens = {
      palette: t.chartPalette,
      grid: t.chartGrid,
      axis: t.chartAxis,
      tooltipBg: t.surface,
      tooltipBorder: t.accent,
    }
    const option = buildForecastOption(
      data.historical,
      data.forecast,
      data.lower ?? [],
      data.upper ?? [],
      data.labels,
      tokens
    )
    const chartBase64 = await renderChartToBase64(
      option,
      Math.round(chartW * 96),
      Math.round(chartH * 96),
      t.surface
    )
    slide.addImage({
      data: chartBase64,
      x: PADDING + i(8), y: chartY + i(8),
      w: chartW - i(16), h: chartH - i(16),
    })
  }

  // Summary block below chart
  if (schema.summary) {
    const sumY = chartY + chartH + i(12)
    slide.addShape('rect' as never, {
      x: PADDING, y: sumY, w: i(4), h: summaryH - i(12),
      fill: { color: hex(t.accent) } as never,
      line: { type: 'none' } as never,
    })
    slide.addText(schema.summary, {
      x: PADDING + i(16), y: sumY, w: chartW - i(16), h: summaryH - i(12),
      fontSize: pt(13), fontFace: 'Inter',
      color: hex(t.foreground), lineSpacingMultiple: 1.4, valign: 'middle',
    })
  }

  // Footer
  slide.addText(`${slideNum} / ${total}`, {
    x: PPTX_W - i(120), y: PPTX_H - i(32), w: i(100), h: i(20),
    fontSize: pt(10), fontFace: 'Inter',
    color: hex(t.muted), align: 'right', valign: 'middle',
  })
}
