import type { RecommendationSlideSchema, Priority } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { PptxSlide } from '../../utils/types'
import { PPTX_W, PPTX_H, i, pt } from '../../utils/coords'
import { hex, accentGradient } from '../../utils/colors'

const PRIORITY_COLOR: Record<Priority, string> = {
  high:   '#ef4444',
  medium: '#f59e0b',
  low:    '#22c55e',
}

const PADDING = i(56)

export function buildRecommendationSlide(
  slide: PptxSlide,
  schema: RecommendationSlideSchema,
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

  const recs = schema.recommendations.slice(0, 4)
  const cardAreaY = i(100)
  const cardAreaH = PPTX_H - cardAreaY - i(44)
  const gap = i(12)
  const cardH = (cardAreaH - gap * (recs.length - 1)) / recs.length
  const cardW = PPTX_W - 2 * PADDING

  recs.forEach((rec, idx) => {
    const cy = cardAreaY + idx * (cardH + gap)
    const priority = rec.priority ?? 'medium'
    const pColor = PRIORITY_COLOR[priority]

    // Card
    slide.addShape('roundRect' as never, {
      x: PADDING, y: cy, w: cardW, h: cardH,
      fill: { color: hex(t.surface) } as never,
      line: { color: hex(t.border), width: 0.5 } as never,
      rectRadius: 0.1,
    })

    // Dim large index number (decorative)
    slide.addText(String(idx + 1).padStart(2, '0'), {
      x: PADDING + i(16), y: cy + (cardH - i(60)) / 2, w: i(56), h: i(56),
      fontSize: pt(44), fontFace: 'Inter', bold: true,
      color: hex(t.muted), align: 'left', valign: 'middle',
    })

    // Content area (after the index number)
    const contentX = PADDING + i(80)
    const contentW = cardW - i(96)
    const innerY = cy + i(12)

    // Title row + priority badge
    slide.addText(rec.title, {
      x: contentX, y: innerY, w: contentW - i(80), h: i(22),
      fontSize: pt(15), fontFace: 'Inter', bold: true,
      color: hex(t.foreground), valign: 'top',
    })
    slide.addText(priority.toUpperCase(), {
      x: PADDING + cardW - i(88), y: innerY, w: i(72), h: i(18),
      fontSize: 8, fontFace: 'Inter', bold: true,
      color: hex(pColor), align: 'right', charSpacing: 0.5, valign: 'top',
    })

    // Description
    slide.addText(rec.description, {
      x: contentX, y: innerY + i(26), w: contentW, h: cardH - i(60),
      fontSize: pt(12), fontFace: 'Inter',
      color: hex(t.muted), lineSpacingMultiple: 1.4, valign: 'top',
    })

    // Impact / Effort tags
    if (rec.impact || rec.effort) {
      const tagY = cy + cardH - i(22)
      const tags = [rec.impact && `Impact: ${rec.impact}`, rec.effort && `Effort: ${rec.effort}`]
        .filter(Boolean).join('  ·  ')
      slide.addText(tags, {
        x: contentX, y: tagY, w: contentW, h: i(16),
        fontSize: 8, fontFace: 'Inter',
        color: hex(t.muted), charSpacing: 0.5, valign: 'middle',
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
