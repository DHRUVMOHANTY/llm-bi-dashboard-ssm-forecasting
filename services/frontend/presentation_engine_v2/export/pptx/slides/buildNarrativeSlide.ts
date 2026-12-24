import type { NarrativeSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { PptxSlide } from '../../utils/types'
import { PPTX_W, PPTX_H, i, pt } from '../../utils/coords'
import { hex, accentGradient } from '../../utils/colors'

const PADDING = i(64)

export function buildNarrativeSlide(
  slide: PptxSlide,
  schema: NarrativeSlideSchema,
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
    x: PADDING, y: i(36), w: PPTX_W - 2 * PADDING, h: i(42),
    fontSize: pt(28), fontFace: 'Inter', bold: true,
    color: hex(t.foreground), valign: 'top',
  })

  const hasHighlights = schema.highlights && schema.highlights.length > 0
  const textColW = hasHighlights ? PPTX_W * 0.52 - PADDING : PPTX_W - 2 * PADDING

  // Blockquote accent bar
  if (schema.quote) {
    slide.addShape('rect' as never, {
      x: PADDING, y: i(100), w: 0.04, h: i(80),
      fill: { color: hex(t.accent) } as never,
      line: { type: 'none' } as never,
    })
    slide.addText(`"${schema.quote}"`, {
      x: PADDING + i(16), y: i(100), w: textColW - i(24), h: i(80),
      fontSize: pt(18), fontFace: 'Inter', italic: true,
      color: hex(t.foreground), lineSpacingMultiple: 1.5, valign: 'middle',
    })
    if (schema.author) {
      slide.addText(`— ${schema.author}`, {
        x: PADDING + i(16), y: i(188), w: textColW - i(24), h: i(20),
        fontSize: pt(11), fontFace: 'Inter',
        color: hex(t.muted), valign: 'top',
      })
    }
  }

  // Body text
  slide.addText(schema.text, {
    x: PADDING, y: i(224), w: textColW, h: PPTX_H - i(224) - i(56),
    fontSize: pt(15), fontFace: 'Inter',
    color: hex(t.foreground), lineSpacingMultiple: 1.6, valign: 'top',
  })

  // Highlights column (numbered cards)
  if (hasHighlights) {
    const hColX = PPTX_W * 0.54
    const hColW = PPTX_W - hColX - PADDING
    const cardH = (PPTX_H - i(36) - i(36) - i(8) * (schema.highlights!.length - 1)) / schema.highlights!.length

    schema.highlights!.forEach((hl, idx) => {
      const cy = i(36) + idx * (cardH + i(8))
      slide.addShape('roundRect' as never, {
        x: hColX, y: cy, w: hColW, h: cardH,
        fill: { color: hex(t.surface) } as never,
        line: { color: hex(t.border), width: 0.5 } as never,
        rectRadius: 0.08,
      })
      // Index number
      const numStr = String(idx).padStart(2, '0')
      slide.addText(numStr, {
        x: hColX + i(16), y: cy + i(10), w: i(32), h: i(32),
        fontSize: pt(22), fontFace: 'Inter', bold: true,
        color: hex(t.accent), valign: 'top', align: 'left',
      })
      // Highlight text
      slide.addText(hl, {
        x: hColX + i(56), y: cy + i(10), w: hColW - i(72), h: cardH - i(20),
        fontSize: pt(12), fontFace: 'Inter',
        color: hex(t.foreground), lineSpacingMultiple: 1.4, valign: 'middle',
      })
    })
  }

  // Footer
  slide.addText(`${slideNum} / ${total}`, {
    x: PPTX_W - i(120), y: PPTX_H - i(32), w: i(100), h: i(20),
    fontSize: pt(10), fontFace: 'Inter',
    color: hex(t.muted), align: 'right', valign: 'middle',
  })
}
