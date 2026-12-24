// Minimal duck-type for a pptxgenjs slide instance.
// Avoids TypeScript import gymnastics with the CommonJS pptxgenjs package.
// All slide builders accept this type; the real pptxgenjs Slide is structurally compatible.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type PptxSlide = any
