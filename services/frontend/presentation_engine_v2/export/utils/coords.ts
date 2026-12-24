// Coordinate mapping from our 1280×720 slide canvas to pptxgenjs LAYOUT_WIDE (13.33"×7.5").
// 1280/13.33 = 7.5/720 ≈ 96 DPI — a single scale factor covers both axes.

export const PPTX_W = 13.33
export const PPTX_H = 7.5

// Pixels → inches (applies to x, y, w, h uniformly at 96 DPI)
export const i = (px: number): number => +(px / 96).toFixed(4)

// Screen pixels → points (for font sizes). 1pt = 1/72" → px * 0.75
export const pt = (px: number): number => Math.round(px * 0.75)
