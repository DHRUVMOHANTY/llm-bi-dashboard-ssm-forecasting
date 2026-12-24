'use client'

// Off-screen slide capture component.
// Renders each slide at native 1280×720 in a hidden fixed div,
// waits for Framer Motion animations + ECharts to settle, then
// captures a 2× PNG via html2canvas and advances to the next slide.
// Only mounted during PPTX export — invisible to the user.

import { useState, useEffect, useRef, useMemo } from 'react'
import { SlideRenderer } from '@/presentation_engine_v2/slides/SlideRenderer'
import { resolveDesignSystem } from '@/presentation_engine_v2/design_system'
import type { SlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'

// How long to wait after React renders before capturing.
// Must exceed the longest Framer Motion animation (≈500ms) + ECharts init (≈150ms).
const SETTLE_MS = 800

interface SlideImageCapturerProps {
  slides: SlideSchema[]
  theme: SlideTheme
  onProgress: (current: number, total: number) => void
  onDone: (imageDataUrls: string[]) => void
  onError: (err: Error) => void
}

export function SlideImageCapturer({
  slides,
  theme,
  onProgress,
  onDone,
  onError,
}: SlideImageCapturerProps) {
  const [idx, setIdx] = useState(0)
  const collected = useRef<string[]>([])
  const containerRef = useRef<HTMLDivElement>(null)
  const ds = useMemo(() => resolveDesignSystem({ theme }), [theme])

  useEffect(() => {
    const el = containerRef.current
    if (!el) return

    let cancelled = false
    const timer = setTimeout(async () => {
      if (cancelled) return
      try {
        const html2canvas = (await import('html2canvas')).default
        const canvas = await html2canvas(el, {
          useCORS: true,
          allowTaint: false,
          scale: 2,             // 2× → 2560×1440 PNG (crisp at any PPTX zoom)
          width: 1280,
          height: 720,
          windowWidth: 1280,
          windowHeight: 720,
          backgroundColor: null,
          logging: false,
          imageTimeout: 5000,
        })
        const dataUrl = canvas.toDataURL('image/png', 0.96)
        collected.current.push(dataUrl)
        onProgress(collected.current.length, slides.length)

        if (!cancelled) {
          if (idx < slides.length - 1) {
            setIdx(i => i + 1)
          } else {
            onDone(collected.current)
          }
        }
      } catch (err) {
        if (!cancelled) onError(err instanceof Error ? err : new Error(String(err)))
      }
    }, SETTLE_MS)

    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [idx])

  const slide = slides[idx]

  return (
    // Fixed far off-screen — renders at full 1280×720 but invisible to user.
    // position:fixed ensures layout flow is not disrupted.
    // opacity is NOT set to 0 — the browser must render the element at full quality.
    <div
      aria-hidden="true"
      style={{
        position: 'fixed',
        left: 9999,
        top: 0,
        width: 1280,
        height: 720,
        pointerEvents: 'none',
        zIndex: -9999,
        overflow: 'hidden',
      }}
    >
      {/* Kill animations so html2canvas sees final frame, not mid-transition state */}
      <style>{`
        .slide-capture-root * {
          animation-duration: 0.001ms !important;
          animation-delay: 0s !important;
          transition-duration: 0.001ms !important;
        }
      `}</style>
      <div
        ref={containerRef}
        className="slide-capture-root"
        style={{ width: 1280, height: 720, position: 'relative', overflow: 'hidden' }}
      >
        <SlideRenderer
          slide={slide}
          theme={theme}
          ds={ds}
          slideNumber={idx + 1}
          totalSlides={slides.length}
        />
      </div>
    </div>
  )
}
