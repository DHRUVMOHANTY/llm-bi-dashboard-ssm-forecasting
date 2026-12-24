// On-screen slide capture.
// The slide is already rendered and in-viewport inside SlideCanvas.
// The capture target ([data-slide-capture]) has a CSS transform: scale(x) applied so it
// fits the viewport — but html2canvas reads getBoundingClientRect() which returns the
// SCALED dimensions, not the native 1280×720. Capturing a scaled element produces a
// blurry or wrongly-sized image.
//
// Fix: temporarily remove the transform (+ pin to top-left at z:-1 so the overlay hides it),
// wait two animation frames for the browser to repaint at native size, capture, restore.

export async function captureVisibleSlide(): Promise<string> {
  const el = document.querySelector('[data-slide-capture]') as HTMLElement | null
  if (!el) throw new Error('[data-slide-capture] not found — is SlideCanvas mounted?')

  // Store every style property we'll touch
  const saved = {
    transform:  el.style.transform,
    position:   el.style.position,
    top:        el.style.top,
    left:       el.style.left,
    zIndex:     el.style.zIndex,
    boxShadow:  el.style.boxShadow,
  }

  // Move element to top-left of viewport at native 1280×720 (no scale, no shadow).
  // zIndex: -1 puts it behind the export overlay (zIndex: 20) — user sees nothing.
  Object.assign(el.style, {
    transform:  'none',
    position:   'fixed',
    top:        '0',
    left:       '0',
    zIndex:     '-1',
    boxShadow:  'none',
  })

  // Wait two rAF cycles so the browser repaints with the new styles before we measure
  await new Promise<void>(r => requestAnimationFrame(() => requestAnimationFrame(r)))

  const html2canvas = (await import('html2canvas')).default

  const canvas = await html2canvas(el, {
    scale:        2,        // 2× → 2560×1440 PNG, crisp in PowerPoint / PDF at any zoom
    useCORS:      true,
    allowTaint:   false,
    width:        1280,
    height:       720,
    x:            0,
    y:            0,
    scrollX:      0,
    scrollY:      0,
    windowWidth:  1280,
    windowHeight: 720,
    logging:      false,
    imageTimeout: 8000,
  })

  // Restore original styles exactly
  Object.assign(el.style, saved)

  return canvas.toDataURL('image/png', 0.96)
}
