import type { HeroSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { PptxSlide } from '../../utils/types'
import { PPTX_W, PPTX_H, i, pt } from '../../utils/coords'
import { hex, accentGradient } from '../../utils/colors'

export function buildHeroSlide(
  slide: PptxSlide,
  schema: HeroSlideSchema,
  t: SlideTheme,
  slideNum: number,
  total: number
): void {
  slide.background = { color: hex(t.background) }

  // Top accent gradient bar
  slide.addShape('rect' as never, {
    x: 0, y: 0, w: PPTX_W, h: 0.04,
    fill: accentGradient(t.accent, t.accentSecondary) as never,
    line: { type: 'none' } as never,
  })

  // Ambient glow orb (top-right) — semi-transparent accent rect
  slide.addShape('rect' as never, {
    x: PPTX_W - 5, y: 0, w: 5, h: 3,
    fill: { color: hex(t.accent), alpha: 88 } as never,
    line: { type: 'none' } as never,
  })

  // Pre-title accent line
  slide.addShape('rect' as never, {
    x: i(96), y: i(200), w: i(56), h: i(4),
    fill: accentGradient(t.accent, t.accentSecondary) as never,
    line: { type: 'none' } as never,
  })

  // Title
  slide.addText(schema.title, {
    x: i(96), y: i(230), w: i(880), h: i(90),
    fontSize: pt(56),
    fontFace: 'Inter',
    bold: true,
    color: hex(t.foreground),
    charSpacing: -0.5,
    valign: 'top',
  })

  let nextY = i(330)

  // Subtitle
  if (schema.subtitle) {
    slide.addText(schema.subtitle, {
      x: i(96), y: nextY, w: i(900), h: i(36),
      fontSize: pt(22),
      fontFace: 'Inter',
      color: hex(t.accent),
      valign: 'top',
    })
    nextY += i(50)
  }

  // Description
  if (schema.description) {
    slide.addText(schema.description, {
      x: i(96), y: nextY, w: i(640), h: i(80),
      fontSize: pt(15),
      fontFace: 'Inter',
      color: hex(t.muted),
      lineSpacingMultiple: 1.5,
      valign: 'top',
    })
    nextY += i(100)
  }

  // Metadata row (company · presenter · date)
  const metaItems = [schema.company, schema.presenter, schema.date].filter(Boolean) as string[]
  if (metaItems.length > 0) {
    const metaText = metaItems.join('   ·   ')
    slide.addText(metaText, {
      x: i(96), y: nextY + i(20), w: i(800), h: i(24),
      fontSize: pt(12),
      fontFace: 'Inter',
      color: hex(t.muted),
      valign: 'top',
    })
  }

  // Bottom brand strip background
  const stripY = PPTX_H - i(52)
  slide.addShape('rect' as never, {
    x: 0, y: stripY, w: PPTX_W, h: i(52),
    fill: { color: hex(t.surface), alpha: 20 } as never,
    line: { color: hex(t.border), width: 0.5 } as never,
  })

  // Company name (bottom left)
  slide.addText(schema.company ?? 'AI BI Platform', {
    x: i(48), y: stripY + i(12), w: i(400), h: i(28),
    fontSize: pt(10),
    fontFace: 'Inter',
    color: hex(t.muted),
    valign: 'middle',
  })

  // Slide counter (bottom right)
  slide.addText(`${slideNum} / ${total}`, {
    x: PPTX_W - i(120), y: stripY + i(12), w: i(100), h: i(28),
    fontSize: pt(10),
    fontFace: 'Inter',
    color: hex(t.muted),
    align: 'right',
    valign: 'middle',
  })
}
