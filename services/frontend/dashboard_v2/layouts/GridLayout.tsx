'use client'

import 'react-grid-layout/css/styles.css'
import 'react-resizable/css/styles.css'
import { useState, useEffect } from 'react'
import { Responsive, WidthProvider } from 'react-grid-layout'
import type { Layout } from 'react-grid-layout'

const ResponsiveGridLayout = WidthProvider(Responsive)

export interface WidgetLayout {
  i: string
  x: number
  y: number
  w: number
  h: number
  minW?: number
  minH?: number
  static?: boolean
  isDraggable?: boolean
  isResizable?: boolean
}

interface GridLayoutProps {
  items: WidgetLayout[]
  children: React.ReactNode
  onLayoutChange?: (layout: Layout[]) => void
  isDraggable?: boolean
  isResizable?: boolean
  rowHeight?: number
  margin?: number
}

export function GridLayout({
  items,
  children,
  onLayoutChange,
  isDraggable = true,
  isResizable = true,
  rowHeight = 80,
  margin = 14,
}: GridLayoutProps) {
  // WidthProvider measures the DOM container — it reads 0 on SSR/hydration.
  // Defer rendering until the client has a real measured width.
  const [mounted, setMounted] = useState(false)
  useEffect(() => { setMounted(true) }, [])

  if (!mounted) return <div className="w-full" style={{ minHeight: 400 }} />

  return (
    <ResponsiveGridLayout
      className="layout"
      layouts={{ lg: items, md: items, sm: items }}
      breakpoints={{ lg: 1200, md: 996, sm: 768, xs: 480, xxs: 0 }}
      cols={{ lg: 12, md: 12, sm: 12, xs: 6, xxs: 4 }}
      rowHeight={rowHeight}
      margin={[margin, margin]}
      containerPadding={[16, 16]}
      isDraggable={isDraggable}
      isResizable={isResizable}
      compactType="vertical"
      draggableHandle="[data-drag-handle]"
      onLayoutChange={onLayoutChange}
      useCSSTransforms
    >
      {children}
    </ResponsiveGridLayout>
  )
}
