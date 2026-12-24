'use client'

import { useMemo } from 'react'
import type { SemanticModel } from '@/shared/utilities/connectors'

/**
 * A schema "model view" — entities as nodes, relationships as cardinality-labelled
 * edges (the diagram Power BI's model view / dbt docs lineage render). Deterministic
 * layout: fact entities down the centre column, dimensions fanned left/right around
 * them, so a star schema reads as a star.
 */

const NODE_W = 184
const NODE_H = 76
const VGAP = 30
const COL_X = { left: 150, center: 500, right: 850 }
const VIEW_W = 1000

interface NodePos { x: number; y: number }

const ROLE_FILL: Record<string, string> = {
  fact:      'hsl(var(--primary) / 0.12)',
  dimension: 'rgb(59 130 246 / 0.10)',
  bridge:    'hsl(var(--muted) / 0.4)',
}
const ROLE_STROKE: Record<string, string> = {
  fact:      'hsl(var(--primary) / 0.55)',
  dimension: 'rgb(59 130 246 / 0.45)',
  bridge:    'hsl(var(--border))',
}

export function RelationshipGraph({ model }: { model: SemanticModel }) {
  const { positions, height } = useMemo(() => layout(model), [model])
  const center = (name: string): NodePos | null => {
    const p = positions[name]
    return p ? { x: p.x + NODE_W / 2, y: p.y + NODE_H / 2 } : null
  }

  return (
    <div className="rounded-xl border border-border bg-card/40 overflow-hidden">
      <svg viewBox={`0 0 ${VIEW_W} ${height}`} className="w-full" style={{ minHeight: 240 }}>
        <defs>
          <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M0,0 L10,5 L0,10 z" fill="hsl(var(--muted-foreground) / 0.55)" />
          </marker>
        </defs>

        {/* edges (child → parent) */}
        {model.relationships.map((r, i) => {
          const a = center(r.from_entity), b = center(r.to_entity)
          if (!a || !b) return null
          const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2
          return (
            <g key={i} opacity={r.is_active ? 1 : 0.4}>
              <line x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                stroke="hsl(var(--muted-foreground) / 0.4)" strokeWidth={1.5}
                strokeDasharray={r.is_active ? undefined : '4 4'} markerEnd="url(#arrow)" />
              <g transform={`translate(${mx}, ${my})`}>
                <rect x={-17} y={-9} width={34} height={18} rx={5}
                  fill="hsl(var(--card))" stroke="hsl(var(--border))" strokeWidth={1} />
                <text x={0} y={1} textAnchor="middle" dominantBaseline="middle"
                  fontSize={10} fontFamily="var(--font-mono, monospace)" fill="hsl(var(--muted-foreground))">
                  {r.cardinality}
                </text>
              </g>
            </g>
          )
        })}

        {/* nodes */}
        {model.entities.map((e) => {
          const p = positions[e.name]
          if (!p) return null
          const measures = e.measures.length
          const dims = e.dimensions.length
          return (
            <g key={e.name} transform={`translate(${p.x}, ${p.y})`}>
              <rect width={NODE_W} height={NODE_H} rx={12}
                fill={ROLE_FILL[e.role] ?? ROLE_FILL.bridge}
                stroke={ROLE_STROKE[e.role] ?? ROLE_STROKE.bridge} strokeWidth={1.5} />
              <text x={14} y={24} fontSize={14} fontWeight={600} fill="hsl(var(--foreground))">{e.name}</text>
              <text x={14} y={42} fontSize={10} fill="hsl(var(--muted-foreground))" letterSpacing="0.04em"
                style={{ textTransform: 'uppercase' }}>{e.role}</text>
              <text x={14} y={62} fontSize={11} fill="hsl(var(--muted-foreground))">
                {measures > 0 ? `${measures} measure${measures > 1 ? 's' : ''}` : ''}
                {measures > 0 && dims > 0 ? ' · ' : ''}
                {dims > 0 ? `${dims} dim${dims > 1 ? 's' : ''}` : ''}
              </text>
              {e.time_dimension && (
                <circle cx={NODE_W - 16} cy={18} r={4} fill="hsl(var(--primary))" />
              )}
            </g>
          )
        })}
      </svg>
    </div>
  )
}

function layout(model: SemanticModel): { positions: Record<string, NodePos>; height: number } {
  const facts = model.entities.filter((e) => e.role === 'fact')
  const dims = model.entities.filter((e) => e.role !== 'fact')
  const left: typeof dims = []
  const right: typeof dims = []
  dims.forEach((d, i) => (i % 2 === 0 ? left : right).push(d))

  const colHeight = (n: number) => n * NODE_H + Math.max(0, n - 1) * VGAP
  const height = Math.max(colHeight(facts.length), colHeight(left.length), colHeight(right.length), NODE_H) + 40

  const place = (list: typeof dims, x: number) => {
    const h = colHeight(list.length)
    const startY = (height - h) / 2
    const pos: Record<string, NodePos> = {}
    list.forEach((e, i) => { pos[e.name] = { x: x - NODE_W / 2, y: startY + i * (NODE_H + VGAP) } })
    return pos
  }

  // If there are no facts, spread everything across the centre as two columns.
  if (facts.length === 0) {
    return { positions: { ...place(left, COL_X.left), ...place(right, COL_X.right) }, height }
  }
  return {
    positions: {
      ...place(facts, COL_X.center),
      ...place(left, COL_X.left),
      ...place(right, COL_X.right),
    },
    height,
  }
}
