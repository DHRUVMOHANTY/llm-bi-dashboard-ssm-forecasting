// Color utilities for pptxgenjs.
// pptxgenjs expects hex strings WITHOUT '#'. All colors must be 6-char hex.

export const hex = (color: string): string =>
  color.replace('#', '').toUpperCase().slice(0, 6)

// Build a solid pptxgenjs fill object
export const solidFill = (color: string) => ({ color: hex(color) })

// Build a 2-stop linear gradient fill using accent + accentSecondary tokens
export const accentGradient = (
  accent: string,
  accentSecondary: string,
  angle = 135
) => ({
  type: 'gradient' as const,
  gradColor: [
    { color: hex(accent), position: 0 },
    { color: hex(accentSecondary), position: 100 },
  ],
  gradAngle: angle,
})

// Hex color with alpha: converts #rrggbb + opacity (0–1) to ARGB string (AA + RRGGBB)
// pptxgenjs uses ARGB format for some alpha-aware fills
export const hexAlpha = (color: string, opacity: number): string => {
  const alpha = Math.round(opacity * 255)
    .toString(16)
    .padStart(2, '0')
    .toUpperCase()
  return alpha + hex(color)
}
