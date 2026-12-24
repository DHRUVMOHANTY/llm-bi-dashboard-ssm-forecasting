import type { ChartSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { ChartThemeTokens } from '@/dashboard_v2/charts'
import type { PptxSlide } from '../../utils/types'
import {
  buildLineOption, buildBarOption, buildAreaOption,
  buildDonutOption, buildStackedBarOption,
} from '@/dashboard_v2/charts'
import { PPTX_W, PPTX_H, i, pt } from '../../utils/coords'
import { hex, accentGradient } from '../../utils/colors'
import { renderChartToBase64 } from '../chartRenderer'

// Chart panel dimensions match ChartSlide.tsx: content area padded 56px each side
const PADDING = i(56)
const HEADER_H = i(100)
const FOOTER_H = i(36)
const CONTENT_W = PPTX_W - 2 * PADDING
const CONTENT_H = PPTX_H - HEADER_H - FOOTER_H - 0.03
const CHART_PANEL_W = CONTENT_W * 0.6
const SUMMARY_PANEL_W = CONTENT_W * 0.38

export async function buildChartSlide(
  slide: PptxSlide,
  schema: ChartSlideSchema,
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

  // Title
  slide.addText(schema.title, {
    x: PADDING, y: i(28), w: CONTENT_W, h: i(40),
    fontSize: pt(26),
    fontFace: 'Inter',
    bold: true,
    color: hex(t.foreground),
    valign: 'top',
  })

  if (schema.subtitle) {
    slide.addText(schema.subtitle, {
      x: PADDING, y: i(74), w: CONTENT_W, h: i(20),
      fontSize: pt(13),
      fontFace: 'Inter',
      color: hex(t.muted),
      valign: 'top',
    })
  }

  const hasSummary = Boolean(schema.summary || schema.insight)
  const chartW = hasSummary ? CHART_PANEL_W : CONTENT_W
  const contentY = HEADER_H + 0.03

  // Chart panel background (rounded rect)
  slide.addShape('roundRect' as never, {
    x: PADDING, y: contentY, w: chartW, h: CONTENT_H,
    fill: { color: hex(t.surface) } as never,
    line: { color: hex(t.border), width: 0.5 } as never,
    rectRadius: 0.1,
  })

  // Build and render chart
  const tokens: ChartThemeTokens = {
    palette: t.chartPalette,
    grid: t.chartGrid,
    axis: t.chartAxis,
    tooltipBg: t.surface,
    tooltipBorder: t.accent,
  }
  const d = schema.computedData as Parameters<typeof buildLineOption>[0]
  let option
  switch (schema.chartType) {
    case 'bar':         option = buildBarOption(d, tokens); break
    case 'stacked_bar': option = buildStackedBarOption(d, tokens); break
    case 'area':        option = buildAreaOption(d, tokens); break
    case 'donut':       option = buildDonutOption(d, tokens); break
    default:            option = buildLineOption(d, tokens, true)
  }

  // Chart rendered at 2× for crisp PPTX output
  const chartPxW = Math.round(chartW * 96 * 2)
  const chartPxH = Math.round(CONTENT_H * 96 * 2)
  const chartBase64 = await renderChartToBase64(option, chartPxW / 2, chartPxH / 2, t.surface)

  slide.addImage({
    data: chartBase64,
    x: PADDING + i(8), y: contentY + i(8),
    w: chartW - i(16), h: CONTENT_H - i(16),
  })

  // Summary + insight panels
  if (hasSummary) {
    const panelX = PADDING + CHART_PANEL_W + i(24)
    let panelY = contentY

    if (schema.summary) {
      const summaryH = schema.insight ? CONTENT_H * 0.58 : CONTENT_H
      slide.addShape('roundRect' as never, {
        x: panelX, y: panelY, w: SUMMARY_PANEL_W, h: summaryH,
        fill: { color: hex(t.surface) } as never,
        line: { color: hex(t.border), width: 0.5 } as never,
        rectRadius: 0.1,
      })
      slide.addText('ANALYSIS', {
        x: panelX + i(20), y: panelY + i(20), w: SUMMARY_PANEL_W - i(40), h: i(14),
        fontSize: 8, fontFace: 'Inter', bold: true,
        color: hex(t.muted), charSpacing: 1, valign: 'top',
      })
      slide.addText(schema.summary, {
        x: panelX + i(20), y: panelY + i(40), w: SUMMARY_PANEL_W - i(40), h: summaryH - i(60),
        fontSize: pt(13), fontFace: 'Inter',
        color: hex(t.foreground), lineSpacingMultiple: 1.5, valign: 'top',
      })
      panelY += summaryH + i(16)
    }

    if (schema.insight) {
      const insightH = CONTENT_H - (schema.summary ? CONTENT_H * 0.58 + i(16) : 0)
      // Accent-bordered insight card
      slide.addShape('roundRect' as never, {
        x: panelX, y: panelY, w: SUMMARY_PANEL_W, h: insightH,
        fill: { color: hex(t.accent), alpha: 95 } as never,
        line: { color: hex(t.accent), width: 0.5 } as never,
        rectRadius: 0.1,
      })
      // Left accent border
      slide.addShape('rect' as never, {
        x: panelX, y: panelY, w: 0.04, h: insightH,
        fill: { color: hex(t.accent) } as never,
        line: { type: 'none' } as never,
      })
      slide.addText('KEY INSIGHT', {
        x: panelX + i(16), y: panelY + i(16), w: SUMMARY_PANEL_W - i(24), h: i(14),
        fontSize: 8, fontFace: 'Inter', bold: true,
        color: hex(t.accent), charSpacing: 1, valign: 'top',
      })
      slide.addText(schema.insight, {
        x: panelX + i(16), y: panelY + i(36), w: SUMMARY_PANEL_W - i(24), h: insightH - i(56),
        fontSize: pt(13), fontFace: 'Inter',
        color: hex(t.foreground), lineSpacingMultiple: 1.5, valign: 'top',
      })
    }
  }

  // Footer
  slide.addShape('rect' as never, {
    x: 0, y: PPTX_H - i(36), w: PPTX_W, h: i(36),
    fill: { color: hex(t.background) } as never,
    line: { color: hex(t.border), width: 0.5 } as never,
  })
  slide.addText(`${slideNum} / ${total}`, {
    x: PPTX_W - i(120), y: PPTX_H - i(28), w: i(100), h: i(20),
    fontSize: pt(10), fontFace: 'Inter',
    color: hex(t.muted), align: 'right', valign: 'middle',
  })
}
