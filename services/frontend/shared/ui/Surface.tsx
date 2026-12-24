import { forwardRef } from 'react'
import { cn } from '@/shared/utilities/cn'

// ── DS V4 · Surface ───────────────────────────────────────────────────────────
// The ONE card primitive. Every panel/card across dashboard, memo, workspace and
// studio composes this so the product reads as one design system, not three.
//
// DS V4 laws encoded here (do not reintroduce the tells these replace):
//   • radius 12px (rounded-xl) for cards — no rounded-2xl/3xl drift.
//   • hairline border, single source of elevation. Borders-first: shadow is OFF by
//     default; `elevated` adds ONE subtle shadow. Never border + wide shadow together.
//   • flat fill (bg-card). No top-accent stripe, no side-stripe, no gradient chrome.
//   • never nest a Surface inside a Surface — use spacing/dividers for inner grouping.

export interface SurfaceProps extends React.HTMLAttributes<HTMLDivElement> {
  /** Adds a single restrained shadow for cards that must lift off the page. */
  elevated?: boolean
  /** Hover affordance for clickable cards (workspace tiles, list rows). */
  interactive?: boolean
}

/** The shell class — exported so specialised wrappers (e.g. draggable widgets) can
 *  conform to the same language without re-importing the component. */
export const SURFACE_SHELL = 'rounded-xl border border-border bg-card text-card-foreground'

export const Surface = forwardRef<HTMLDivElement, SurfaceProps>(
  ({ className, elevated = false, interactive = false, ...props }, ref) => (
    <div
      ref={ref}
      className={cn(
        SURFACE_SHELL,
        elevated && 'shadow-sm',
        interactive &&
          'transition-colors duration-200 hover:border-primary/30 hover:bg-secondary/40',
        className
      )}
      {...props}
    />
  )
)
Surface.displayName = 'Surface'
