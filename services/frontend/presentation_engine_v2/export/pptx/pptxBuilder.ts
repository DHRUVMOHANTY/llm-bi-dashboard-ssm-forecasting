import type { PresentationSchema, SlideSchema } from '@/shared/schema_types/presentation'
import { getSlideTheme } from '@/presentation_engine_v2/themes'
import { buildHeroSlide } from './slides/buildHeroSlide'
import { buildKpiSlide } from './slides/buildKpiSlide'
import { buildChartSlide } from './slides/buildChartSlide'
import { buildForecastSlide } from './slides/buildForecastSlide'
import { buildNarrativeSlide } from './slides/buildNarrativeSlide'
import { buildInsightSlide } from './slides/buildInsightSlide'
import { buildRecommendationSlide } from './slides/buildRecommendationSlide'

export async function buildPptx(schema: PresentationSchema): Promise<unknown> {
  const PptxGenJS = (await import('pptxgenjs')).default
  const pptx = new PptxGenJS()

  pptx.layout = 'LAYOUT_WIDE'
  pptx.title = schema.title
  if (schema.branding?.companyName) pptx.company = schema.branding.companyName

  const theme = getSlideTheme(schema.theme?.themeId)
  const total = schema.slides.length

  for (let idx = 0; idx < schema.slides.length; idx++) {
    const slideSchema = schema.slides[idx] as SlideSchema
    const slideNum = idx + 1
    const slide = pptx.addSlide()

    switch (slideSchema.type) {
      case 'hero':
        buildHeroSlide(slide, slideSchema, theme, slideNum, total)
        break
      case 'kpi':
        buildKpiSlide(slide, slideSchema, theme, slideNum, total)
        break
      case 'chart':
        await buildChartSlide(slide, slideSchema, theme, slideNum, total)
        break
      case 'forecast':
        await buildForecastSlide(slide, slideSchema, theme, slideNum, total)
        break
      case 'narrative':
        buildNarrativeSlide(slide, slideSchema, theme, slideNum, total)
        break
      case 'insight':
        buildInsightSlide(slide, slideSchema, theme, slideNum, total)
        break
      case 'recommendation':
        buildRecommendationSlide(slide, slideSchema, theme, slideNum, total)
        break
      default:
        // Unknown slide type — add a blank slide with title to keep slide count intact
        slide.addText((slideSchema as { type: string }).type, {
          x: 1, y: 3, w: 11.33, h: 1,
          fontSize: 20, fontFace: 'Inter', color: '666666', align: 'center',
        })
    }
  }

  return pptx
}
