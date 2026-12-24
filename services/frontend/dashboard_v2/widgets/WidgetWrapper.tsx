'use client'

import React from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { cn } from '@/shared/utilities/cn'
import { Skeleton } from '@/shared/ui'

// ── Error Boundary ────────────────────────────────────────────────────────────
// Class component required by React's error boundary API.

interface ErrorBoundaryState { hasError: boolean; message: string }

class WidgetErrorBoundary extends React.Component<
  { children: React.ReactNode; title?: string },
  ErrorBoundaryState
> {
  constructor(props: { children: React.ReactNode; title?: string }) {
    super(props)
    this.state = { hasError: false, message: '' }
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, message: error.message }
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex flex-col items-center justify-center h-full gap-2 p-4 rounded-lg border border-destructive/30 bg-destructive/5">
          <span className="text-xs font-medium text-destructive/80">Widget error</span>
          <span className="text-xs text-muted-foreground text-center line-clamp-2">
            {this.state.message || 'Unexpected rendering error'}
          </span>
        </div>
      )
    }
    return this.props.children
  }
}

// ── WidgetWrapper ─────────────────────────────────────────────────────────────

export interface WidgetWrapperProps {
  title?: string
  children: React.ReactNode
  loading?: boolean
  /** Grid position used to stagger the enter animation */
  animationIndex?: number
  className?: string
  headerRight?: React.ReactNode
  noPadding?: boolean
}

export const WidgetWrapper = React.memo(function WidgetWrapper({
  title,
  children,
  loading = false,
  animationIndex = 0,
  className,
  headerRight,
  noPadding = false,
}: WidgetWrapperProps) {
  // Motion craft: a strong ease-out curve (built-in easeOut is too weak), a short stagger, and a
  // reduced-motion path that drops the movement (keeps a quick fade) instead of animating anyway.
  const reduce = useReducedMotion()
  const delay = reduce ? 0 : animationIndex * 0.04

  return (
    <motion.div
      // DS V4 — conforms to the Surface language (hairline border, radius 12, flat fill).
      // glass supplies the themed border + a single subtle shadow; no top-accent stripe.
      className={cn('glass flex flex-col h-full rounded-xl overflow-hidden', className)}
      initial={reduce ? { opacity: 0 } : { opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reduce ? 0.15 : 0.3, delay, ease: [0.22, 1, 0.36, 1] }}
    >
      {/* Drag handle + header — a real sentence-case title, not an uppercase eyebrow. */}
      {title && (
        <div
          className="flex items-center justify-between px-4 py-3 border-b border-border/50 cursor-grab active:cursor-grabbing shrink-0"
          data-drag-handle
        >
          <span className="text-[12px] font-semibold text-foreground/70 tracking-[-0.005em] truncate">
            {title}
          </span>
          {headerRight && <div className="ml-2 shrink-0">{headerRight}</div>}
        </div>
      )}

      {/* Content */}
      <div className={cn('flex-1 min-h-0', !noPadding && 'p-4')}>
        <WidgetErrorBoundary title={title}>
          {loading ? <LoadingSkeleton /> : children}
        </WidgetErrorBoundary>
      </div>
    </motion.div>
  )
})

function LoadingSkeleton() {
  return (
    <div className="flex flex-col gap-3 h-full">
      <Skeleton className="h-6 w-1/3" />
      <Skeleton className="h-10 w-2/3" />
      <Skeleton className="flex-1" />
    </div>
  )
}
