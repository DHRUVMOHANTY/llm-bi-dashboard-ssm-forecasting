// Public export API for the presentation engine.
// All formats (PPTX, PDF, PNG) use the same on-screen capture pipeline:
//   1. PresentationRenderer navigates through each slide programmatically
//   2. captureVisibleSlide() snapshots the in-viewport 1280×720 native canvas
//   3. The captured images are assembled into the target format

export { buildImagePptx } from './pptx/buildImagePptx'
export { buildPdf } from './pdf/buildPdf'
export { captureVisibleSlide } from './onScreenCapture'
