'use client'

import React from 'react'
import { Lightbulb, TrendingUp, TrendingDown, AlertTriangle, Info, Minus } from 'lucide-react'
import { cn } from '@/shared/utilities/cn'
import { Badge } from '@/shared/ui'
import { WidgetWrapper } from './WidgetWrapper'
import type { InsightWidgetSchema, InsightSeverity } from '@/shared/schema_types/dashboard'

interface InsightWidgetProps {
  schema: InsightWidgetSchema
  animationIndex?: number
}

const severityConfig: Record<InsightSeverity, {
  icon: React.ElementType
  badgeVariant: 'success' | 'error' | 'secondary' | 'warning' | 'default'
  barClass: string
  bgClass: string
  label: string
}> = {
  positive: { icon: TrendingUp,     badgeVariant: 'success',   barClass: 'bg-green-400',  bgClass: 'bg-green-400/5',  label: 'Positive' },
  negative: { icon: TrendingDown,   badgeVariant: 'error',     barClass: 'bg-red-400',    bgClass: 'bg-red-400/5',    label: 'Negative' },
  warning:  { icon: AlertTriangle,  badgeVariant: 'warning',   barClass: 'bg-yellow-400', bgClass: 'bg-yellow-400/5', label: 'Warning' },
  info:     { icon: Info,           badgeVariant: 'default',   barClass: 'bg-primary',    bgClass: 'bg-primary/5',    label: 'Info' },
  neutral:  { icon: Minus,          badgeVariant: 'secondary', barClass: 'bg-border',     bgClass: '',                label: 'Neutral' },
}

export const InsightWidget = React.memo(function InsightWidget({ schema, animationIndex }: InsightWidgetProps) {
  const cfg = severityConfig[schema.severity ?? 'neutral']
  const { icon: Icon } = cfg

  return (
    <WidgetWrapper title={schema.title} animationIndex={animationIndex} noPadding>
      {/* Aurora: severity is signalled by the icon + badge + subtle bg tint, not a side-stripe. */}
      <div className={cn('flex rounded-b-xl overflow-hidden', cfg.bgClass)}>
        <div className="flex flex-col gap-3 p-4 flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <div className={cn('p-1.5 rounded-lg', cfg.bgClass)}>
              <Icon className="w-3.5 h-3.5 text-foreground/70" />
            </div>
            <Badge variant={cfg.badgeVariant} className="text-xs">
              {cfg.label}
            </Badge>
          </div>

          {schema.text && schema.text.trim() && (
            <p className="text-sm text-foreground/90 leading-relaxed">
              {schema.text}
            </p>
          )}

          {schema.tags && schema.tags.length > 0 && (
            <div className="flex flex-wrap gap-1">
              {schema.tags.map((tag) => (
                <span
                  key={tag}
                  className="px-2 py-0.5 text-xs rounded-full bg-muted/50 text-muted-foreground"
                >
                  {tag}
                </span>
              ))}
            </div>
          )}
        </div>

        {/* AI generated indicator */}
        <div className="flex items-start p-3 shrink-0">
          <div className="p-1.5 rounded-lg bg-primary/10">
            <Lightbulb className="w-3 h-3 text-primary" />
          </div>
        </div>
      </div>
    </WidgetWrapper>
  )
})
