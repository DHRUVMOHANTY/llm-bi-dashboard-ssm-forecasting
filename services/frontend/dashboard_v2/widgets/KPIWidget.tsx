'use client'

import React, { useMemo } from 'react'
import { TrendingUp, TrendingDown, Minus, AlertTriangle } from 'lucide-react'
import { cn } from '@/shared/utilities/cn'
import { formatNumber, formatCurrency, formatPercent } from '@/shared/utilities/format'
import { WidgetWrapper } from './WidgetWrapper'
import { Surface } from '@/shared/ui'
import type { KpiWidgetSchema } from '@/shared/schema_types/dashboard'

// Analytics Quality Sprint 1 — a small, additive indicator when the Semantic Metric Registry
// flagged this KPI's value (impossible range / incorrect unit / formatting mismatch). Native
// `title` tooltip keeps this a minimal, non-intrusive addition — no new tooltip system.
function SemanticWarningBadge({ schema }: { schema: KpiWidgetSchema }) {
  if (schema.validationState !== 'warning' || !schema.semanticWarning) return null
  return (
    <span title={schema.semanticWarning} className="inline-flex items-center shrink-0">
      <AlertTriangle size={12} className="text-warning" />
    </span>
  )
}

interface KPIWidgetProps {
  schema: KpiWidgetSchema
  animationIndex?: number
  /** 'lead' = the dominant headline metric at the top of the dashboard (large number +
   *  sparkline, the single thing the eye lands on first); 'strip' = a compact supporting
   *  metric beside it (label + number + delta, no chrome); 'full' = the gridded widget
   *  (header + sparkline). Default 'full'. */
  variant?: 'full' | 'strip' | 'lead'
}

function formatValue(value: number, format?: string): string {
  switch (format) {
    case 'currency': return formatCurrency(value)
    case 'percent': return formatPercent(value)
    case 'compact': return formatNumber(value)
    default:
      // Compact large magnitudes (15.5M) so the value never overflows/clips the card;
      // keep modest integers exact (780, 1,250) which read better in full.
      return Math.abs(value) >= 100_000
        ? formatNumber(value)
        : Number.isInteger(value)
        ? value.toLocaleString('en-US')
        : value.toLocaleString('en-US', { maximumFractionDigits: 2 })
  }
}

// Aurora numeric system — renders a formatted value as a tabular-mono magnitude with a muted
// unit register (currency symbol + magnitude suffix at ~0.6em). Theme-token driven (foreground /
// muted-foreground) so it reads correctly on both light and dark dashboard themes. This is what
// makes the KPI read like an intelligence terminal rather than a generic dashboard.
function AuroraNumber({ text, className }: { text: string; className?: string }) {
  const m = text.match(/^([^\d.\-]*)(-?[\d.,]+)(.*)$/)
  if (!m) {
    return <span className={cn('tabular-nums', className)} style={{ fontFamily: 'var(--font-mono)' }}>{text}</span>
  }
  const [, pre, num, suf] = m
  const unit: React.CSSProperties = { fontSize: '0.6em', fontWeight: 500 }
  return (
    <span className={cn('tabular-nums', className)} style={{ fontFamily: 'var(--font-mono)', letterSpacing: '-0.01em' }}>
      {pre && <span className="text-muted-foreground" style={unit}>{pre}</span>}
      {num}
      {suf && <span className="text-muted-foreground" style={{ ...unit, marginLeft: 1 }}>{suf}</span>}
    </span>
  )
}

export const KPIWidget = React.memo(function KPIWidget({ schema, animationIndex, variant = 'full' }: KPIWidgetProps) {
  const data = schema.computedData
  const changePercent = data?.changePercent ?? schema.comparison?.changePercent

  const trendInfo = useMemo(() => {
    if (changePercent === undefined || changePercent === null) return null
    const isPositive = changePercent >= 0
    return {
      isPositive,
      isNeutral: changePercent === 0,
      label: `${isPositive ? '+' : ''}${changePercent.toFixed(1)}%`,
      Icon: changePercent === 0 ? Minus : isPositive ? TrendingUp : TrendingDown,
      colorClass: changePercent === 0
        ? 'text-muted-foreground'
        : isPositive
        ? 'text-success'
        : 'text-destructive',
      bgClass: changePercent === 0
        ? 'bg-muted'
        : isPositive
        ? 'bg-success/10'
        : 'bg-destructive/10',
    }
  }, [changePercent])

  const displayValue = data?.value !== undefined
    ? formatValue(data.value, schema.format)
    : '—'

  // ── Lead card — the dominant headline metric. The ranked #1 KPI rendered large with its
  // sparkline, so the eye lands here first (reading hierarchy: one focal, the rest supporting).
  if (variant === 'lead') {
    return (
      <Surface className="h-full flex flex-col justify-between px-5 py-4 overflow-hidden">
        <div className="min-w-0">
          <span className="flex items-center gap-1.5 text-[12px] font-semibold text-foreground/70 tracking-[-0.005em] truncate">
            {schema.title}
            <SemanticWarningBadge schema={schema} />
          </span>
          <div className="flex items-end gap-3 mt-2 flex-wrap min-w-0">
            <AuroraNumber text={displayValue} className="text-[2.6rem] lg:text-[3rem] font-semibold text-foreground leading-none" />
            {trendInfo && (
              <div className={cn('flex items-center gap-1 px-2 py-0.5 rounded-md shrink-0 mb-1', trendInfo.bgClass)}>
                <trendInfo.Icon className={cn('w-3.5 h-3.5', trendInfo.colorClass)} />
                <span className={cn('text-xs font-semibold tabular-nums', trendInfo.colorClass)}>
                  {trendInfo.label}
                </span>
              </div>
            )}
          </div>
          {data?.previousValue !== undefined && (
            <span className="text-xs text-muted-foreground mt-1.5 block">
              vs {formatValue(data.previousValue, schema.format)} prior
            </span>
          )}
        </div>
        {data?.sparkline && data.sparkline.length > 1 && (
          <SparklineMini values={data.sparkline} positive={trendInfo?.isPositive ?? true} />
        )}
      </Surface>
    )
  }

  // ── Compact strip card — a supporting metric beside the lead. A lean label + big number
  // + delta, no widget chrome or sparkline, so it never clips and reads like a premium
  // executive KPI row (Stripe/Linear). Used by DashboardRenderer's KPI strip.
  if (variant === 'strip') {
    return (
      <Surface className="h-full flex flex-col justify-center px-4 py-3 overflow-hidden">
        <span className="flex items-center gap-1.5 text-[11px] font-semibold text-foreground/70 tracking-[-0.005em] truncate">
          {schema.title}
          <SemanticWarningBadge schema={schema} />
        </span>
        <div className="flex items-end justify-between gap-2 mt-2 min-w-0">
          <AuroraNumber text={displayValue} className="text-[1.6rem] lg:text-[1.85rem] font-semibold text-foreground leading-none truncate" />
          {trendInfo && (
            <div className={cn('flex items-center gap-1 px-1.5 py-0.5 rounded-md shrink-0', trendInfo.bgClass)}>
              <trendInfo.Icon className={cn('w-3 h-3', trendInfo.colorClass)} />
              <span className={cn('text-[11px] font-semibold tabular-nums', trendInfo.colorClass)}>
                {trendInfo.label}
              </span>
            </div>
          )}
        </div>
      </Surface>
    )
  }

  return (
    <WidgetWrapper title={schema.title} animationIndex={animationIndex}
                  headerRight={<SemanticWarningBadge schema={schema} />}>
      <div className="flex flex-col justify-between h-full gap-2">
        {/* Value row — the value already comes compact (448.4M); never truncate it.
            Responsive font + a wrap-capable row keep large values readable across card
            widths, and the trend badge stays shrink-0 beside (or below) the value. */}
        <div className="flex items-start justify-between gap-2 flex-wrap">
          <AuroraNumber text={displayValue} className="text-[2rem] lg:text-metric font-semibold text-foreground leading-none min-w-0" />
          {trendInfo && (
            <div className={cn('flex items-center gap-1 px-2 py-1 rounded-lg shrink-0', trendInfo.bgClass)}>
              <trendInfo.Icon className={cn('w-3 h-3', trendInfo.colorClass)} />
              <span className={cn('text-xs font-semibold tabular-nums', trendInfo.colorClass)}>
                {trendInfo.label}
              </span>
            </div>
          )}
        </div>

        {/* Previous period label */}
        {data?.previousValue !== undefined && (
          <span className="text-xs text-muted-foreground">
            prev: {formatValue(data.previousValue, schema.format)}
          </span>
        )}

        {/* Full-width sparkline */}
        {data?.sparkline && data.sparkline.length > 1 && (
          <SparklineMini values={data.sparkline} positive={trendInfo?.isPositive ?? true} />
        )}

        {schema.comparison?.previousPeriod && (
          <span className="text-[11px] text-muted-foreground/60">
            {schema.comparison?.label ?? 'vs previous period'}
          </span>
        )}
      </div>
    </WidgetWrapper>
  )
})

// Full-width responsive sparkline — scales to card width via viewBox + preserveAspectRatio="none"
function SparklineMini({ values, positive }: { values: number[]; positive: boolean }) {
  const min = Math.min(...values)
  const max = Math.max(...values)
  const range = max - min || 1
  const W = 100
  const H = 28
  const pts = values
    .map((v, i) => `${(i / (values.length - 1)) * W},${H - ((v - min) / range) * (H - 4) + 2}`)
    .join(' ')
  const color = positive ? 'hsl(var(--success))' : 'hsl(var(--destructive))'
  return (
    <div className="w-full opacity-70" style={{ display: 'block' }}>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        preserveAspectRatio="none"
        className="w-full"
        style={{ height: 28, display: 'block' }}
      >
        <polyline
          points={pts}
          fill="none"
          stroke={color}
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    </div>
  )
}
