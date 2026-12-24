import type { PresentationSchema, SlideSchema } from '@/shared/schema_types/presentation'

// Builds a widescreen PDF from pre-captured slide images.
// Each slide is a 2560×1440 PNG (2× scale) embedded at full 13.33"×7.5" (16:9 landscape).
// Speaker notes are NOT embedded in PDF (jsPDF doesn't support standard notes).
export async function buildPdf(
  schema: PresentationSchema,
  slideImages: string[]
): Promise<void> {
  const { jsPDF } = await import('jspdf')

  const doc = new jsPDF({
    orientation: 'landscape',
    unit: 'in',
    format: [13.33, 7.5],
    compress: true,
  })

  const safeName = schema.title.replace(/[^a-z0-9\s]/gi, '').trim().replace(/\s+/g, '_')

  slideImages.forEach((img, idx) => {
    if (idx > 0) doc.addPage([13.33, 7.5], 'landscape')
    // addImage(data, format, x, y, width, height)
    doc.addImage(img, 'PNG', 0, 0, 13.33, 7.5)
  })

  doc.save(`${safeName}_${schema.presentationId}.pdf`)
}
