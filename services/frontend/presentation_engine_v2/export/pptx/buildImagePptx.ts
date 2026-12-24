import type { PresentationSchema, SlideSchema } from '@/shared/schema_types/presentation'

// Builds a PPTX from pre-rendered slide images.
// Each slide is a full 1280×720 PNG captured by html2canvas — 100% visual fidelity.
// Speaker notes are preserved as native PPTX notes on each slide.
export async function buildImagePptx(
  schema: PresentationSchema,
  slideImages: string[]
): Promise<void> {
  const PptxGenJS = (await import('pptxgenjs')).default
  const pptx = new PptxGenJS()

  pptx.layout = 'LAYOUT_WIDE'
  pptx.title = schema.title
  if (schema.branding?.companyName) pptx.company = schema.branding.companyName
  if (schema.branding?.footer) pptx.subject = schema.branding.footer

  schema.slides.forEach((slideSchema, idx) => {
    const imgData = slideImages[idx]
    if (!imgData) return

    const slide = pptx.addSlide()

    // Full-bleed slide image — exact 16:9, no borders
    slide.addImage({
      data: imgData,
      x: 0,
      y: 0,
      w: 13.33,
      h: 7.5,
    })

    // Preserve speaker notes
    const notes = (slideSchema as SlideSchema & { speakerNotes?: string }).speakerNotes
    if (notes) {
      slide.addNotes(notes)
    }
  })

  const safeName = schema.title.replace(/[^a-z0-9\s]/gi, '').trim().replace(/\s+/g, '_')
  await pptx.writeFile({ fileName: `${safeName}_${schema.presentationId}.pptx` })
}
