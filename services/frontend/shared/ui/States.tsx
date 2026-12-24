'use client'

// ── DS V3 · Empty / Error state system ────────────────────────────────────────────
//
// One token-driven primitive for every "there is nothing to show" moment across all three
// surfaces (dashboard, presentation, memo). Centred icon → title → description → optional
// action. Colours come from theme tokens (`--foreground`, `--muted-foreground`, `--destructive`)
// so the same component reads correctly on the light Boardroom theme and the dark editor shell.
//
// Loading is handled by surface-specific skeletons (which mirror real layout) + the shared
// `Skeleton` primitive; these two states cover empty + error.

import type { ReactNode } from 'react'
import { AlertTriangle, Inbox, RefreshCw } from 'lucide-react'

import { cn } from '@/shared/utilities/cn'

interface StateShellProps {
  icon: ReactNode
  title: string
  description?: string
  tone?: 'neutral' | 'danger'
  action?: { label: string; onClick: () => void; icon?: ReactNode }
  hint?: ReactNode
  className?: string
}

function StateShell({ icon, title, description, tone = 'neutral', action, hint, className }: StateShellProps) {
  return (
    <div className={cn('flex flex-col items-center justify-center h-full min-h-80 gap-4 text-center p-8', className)}>
      <div
        className="flex items-center justify-center w-12 h-12 rounded-xl"
        style={tone === 'danger'
          ? { backgroundColor: 'hsl(var(--destructive) / 0.12)', color: 'hsl(var(--destructive))' }
          : { backgroundColor: 'hsl(var(--muted) / 0.5)', color: 'hsl(var(--muted-foreground))' }}
      >
        {icon}
      </div>

      <div className="space-y-1">
        <p className="text-sm font-semibold text-foreground">{title}</p>
        {description && (
          <p className="text-xs text-muted-foreground max-w-xs mx-auto">{description}</p>
        )}
      </div>

      {action && (
        <button
          onClick={action.onClick}
          className="flex items-center gap-2 text-xs px-3 py-1.5 rounded-lg border border-border bg-card/60 text-muted-foreground hover:text-foreground hover:bg-card transition-colors"
        >
          {action.icon}
          {action.label}
        </button>
      )}

      {hint && (
        <code className="text-xs text-muted-foreground/50 font-mono bg-muted/20 px-2 py-1 rounded">
          {hint}
        </code>
      )}
    </div>
  )
}

// ── Empty: a valid surface with nothing to render yet. ──
export function EmptyState({
  title = 'Nothing to show yet',
  description,
  icon,
  action,
  className,
}: {
  title?: string
  description?: string
  icon?: ReactNode
  action?: { label: string; onClick: () => void; icon?: ReactNode }
  className?: string
}) {
  return (
    <StateShell
      icon={icon ?? <Inbox size={22} />}
      title={title}
      description={description}
      action={action}
      className={className}
    />
  )
}

// ── Error: the surface failed to load. 404 is distinguished from a transient failure. ──
export function ErrorState({
  title,
  description,
  error,
  onRetry,
  hint,
  className,
}: {
  title?: string
  description?: string
  error?: unknown
  onRetry?: () => void
  hint?: ReactNode
  className?: string
}) {
  const status = (error as { response?: { status?: number } } | undefined)?.response?.status
  const is404 = status === 404
  const msg = (error as { message?: string } | undefined)?.message

  return (
    <StateShell
      tone="danger"
      icon={<AlertTriangle size={22} />}
      title={title ?? (is404 ? 'Not found' : 'Failed to load')}
      description={description ?? msg ?? 'An unexpected error occurred.'}
      action={onRetry && !is404 ? { label: 'Retry', onClick: onRetry, icon: <RefreshCw size={12} /> } : undefined}
      hint={hint}
      className={className}
    />
  )
}
