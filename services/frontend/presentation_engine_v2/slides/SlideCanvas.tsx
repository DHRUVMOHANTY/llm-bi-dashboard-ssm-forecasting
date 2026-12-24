'use client'

// Fixed 1280×720 slide canvas with CSS transform scaling.
// This is the same approach used by Canva, Google Slides, and Gamma AI:
// a fixed-pixel canvas that scales to fill the container while maintaining 16:9.
// All slide components render in pixel-perfect coordinates regardless of screen size.

import { useState, useEffect, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { SlideRenderer } from './SlideRenderer'
import type { SlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'

export const SLIDE_W = 1280
export const SLIDE_H = 720

interface SlideCanvasProps {
  slide: SlideSchema
  slideIndex: number
  direction: 1 | -1
  theme: SlideTheme
  ds: DesignSystem
  totalSlides: number
}

const slideVariants = {
  enter: (dir: number) => ({
    x: dir > 0 ? 60 : -60,
    opacity: 0,
  }),
  center: {
    x: 0,
    opacity: 1,
    transition: { duration: 0.35, ease: [0.25, 0.46, 0.45, 0.94] as const },
  },
  exit: (dir: number) => ({
    x: dir > 0 ? -60 : 60,
    opacity: 0,
    transition: { duration: 0.25 },
  }),
}

export function SlideCanvas({ slide, slideIndex, direction, theme, ds, totalSlides }: SlideCanvasProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(1)

  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    const update = () => {
      const { width, height } = el.getBoundingClientRect()
      setScale(Math.min(width / SLIDE_W, height / SLIDE_H))
    }
    update()
    const ro = new ResizeObserver(update)
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  return (
    <div
      ref={containerRef}
      className="w-full h-full flex items-center justify-center overflow-hidden"
      style={{ backgroundColor: '#000' }}
    >
      {/* data-slide-capture: the export engine queries this element to find the 1280×720 native canvas */}
      <div
        data-slide-capture="true"
        style={{
          width: SLIDE_W,
          height: SLIDE_H,
          transform: `scale(${scale})`,
          transformOrigin: 'center center',
          position: 'relative',
          flexShrink: 0,
          boxShadow: '0 32px 80px rgba(0,0,0,0.6)',
        }}
      >
        <AnimatePresence mode="wait" custom={direction} initial={false}>
          <motion.div
            key={slideIndex}
            custom={direction}
            variants={slideVariants}
            initial="enter"
            animate="center"
            exit="exit"
            style={{ position: 'absolute', inset: 0, overflow: 'hidden' }}
          >
            <SlideRenderer
              slide={slide}
              theme={theme}
              ds={ds}
              slideNumber={slideIndex + 1}
              totalSlides={totalSlides}
            />
          </motion.div>
        </AnimatePresence>
      </div>
    </div>
  )
}
