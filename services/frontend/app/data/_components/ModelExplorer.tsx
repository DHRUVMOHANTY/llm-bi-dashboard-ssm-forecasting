'use client'

import { useState } from 'react'
import { Boxes, GitBranch, Layers, Sigma, Clock, Hash, Tag, ArrowRight, Network, List } from 'lucide-react'
import { cn } from '@/shared/utilities/cn'
import type { SemanticModel, Measure, Entity } from '@/shared/utilities/connectors'
import { RelationshipGraph } from './RelationshipGraph'

const METRIC_COLORS: Record<string, string> = {
  additive:     'bg-emerald-500/15 text-emerald-400 border-emerald-500/20',
  semi_additive:'bg-amber-500/15 text-amber-400 border-amber-500/20',
  non_additive: 'bg-violet-500/15 text-violet-400 border-violet-500/20',
  derived:      'bg-cyan-500/15 text-cyan-400 border-cyan-500/20',
}
const METRIC_LABEL: Record<string, string> = {
  additive: 'SUM', semi_additive: 'snapshot', non_additive: 'ratio', derived: 'derived',
}
const ROLE_COLORS: Record<string, string> = {
  fact:      'bg-primary/15 text-primary border-primary/20',
  dimension: 'bg-blue-500/15 text-blue-400 border-blue-500/20',
  bridge:    'bg-muted/40 text-muted-foreground border-border',
}

export function ModelExplorer({ model }: { model: SemanticModel }) {
  return (
    <div className="space-y-6">
      <Stats model={model} />

      {/* entities */}
      <section>
        <SectionLabel icon={Boxes} title="Business entities" count={model.entities.length} />
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
          {model.entities.map((e) => <EntityCard key={e.name} entity={e} />)}
        </div>
      </section>

      {/* relationships */}
      {model.relationships.length > 0 && <RelationshipsSection model={model} />}

      {/* derived metrics + hierarchies */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {model.derived_metrics.length > 0 && (
          <section>
            <SectionLabel icon={Sigma} title="Derived metrics" count={model.derived_metrics.length} />
            <div className="rounded-xl border border-border bg-card/40 divide-y divide-border/50">
              {model.derived_metrics.map((m) => (
                <div key={m.name} className="px-4 py-2.5">
                  <div className="flex items-center gap-2">
                    <span className="text-[12.5px] font-medium text-foreground">{m.name}</span>
                    <MetricChip type={m.metric_type} />
                  </div>
                  {m.expression && <code className="text-[11px] text-muted-foreground font-mono">{m.expression}</code>}
                </div>
              ))}
            </div>
          </section>
        )}
        {model.hierarchies.length > 0 && (
          <section>
            <SectionLabel icon={Layers} title="Hierarchies" count={model.hierarchies.length} />
            <div className="rounded-xl border border-border bg-card/40 divide-y divide-border/50">
              {model.hierarchies.map((h) => (
                <div key={h.name} className="px-4 py-2.5">
                  <div className="text-[12.5px] font-medium text-foreground mb-1">{h.name}</div>
                  <div className="flex items-center gap-1 flex-wrap">
                    {h.levels.map((lvl, i) => (
                      <span key={i} className="flex items-center gap-1">
                        <span className="text-[11px] text-muted-foreground">{lvl}</span>
                        {i < h.levels.length - 1 && <ArrowRight size={10} className="text-muted-foreground/40" />}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}
      </div>
    </div>
  )
}

function RelationshipsSection({ model }: { model: SemanticModel }) {
  const [view, setView] = useState<'diagram' | 'list'>('diagram')
  return (
    <section>
      <div className="flex items-center gap-2 mb-2.5">
        <GitBranch size={14} className="text-primary" />
        <h3 className="text-[13px] font-semibold text-foreground">Relationships</h3>
        <span className="text-[11px] text-muted-foreground/60">{model.relationships.length}</span>
        <div className="ml-auto flex items-center gap-0.5 rounded-lg border border-border bg-card/40 p-0.5">
          <Toggle active={view === 'diagram'} onClick={() => setView('diagram')} icon={Network} label="Diagram" />
          <Toggle active={view === 'list'} onClick={() => setView('list')} icon={List} label="List" />
        </div>
      </div>
      {view === 'diagram' ? (
        <RelationshipGraph model={model} />
      ) : (
        <div className="rounded-xl border border-border bg-card/40 divide-y divide-border/50">
          {model.relationships.map((r, i) => (
            <div key={i} className="flex items-center gap-2 px-4 py-2.5 text-[12.5px]">
              <span className="font-medium text-foreground">{r.from_entity}</span>
              <ArrowRight size={13} className="text-muted-foreground/50" />
              <span className="font-medium text-foreground">{r.to_entity}</span>
              <span className="ml-auto font-mono text-[11px] px-1.5 py-0.5 rounded bg-muted/40 text-muted-foreground">{r.cardinality}</span>
              {!r.is_active && <span className="text-[10px] text-muted-foreground/50">inactive</span>}
            </div>
          ))}
        </div>
      )}
    </section>
  )
}

function Toggle({ active, onClick, icon: Icon, label }: { active: boolean; onClick: () => void; icon: React.ElementType; label: string }) {
  return (
    <button onClick={onClick}
      className={cn('flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11.5px] transition-colors',
        active ? 'bg-primary/15 text-primary' : 'text-muted-foreground hover:text-foreground')}>
      <Icon size={12} /> {label}
    </button>
  )
}

function Stats({ model }: { model: SemanticModel }) {
  const measures = model.entities.reduce((a, e) => a + e.measures.length, 0) + model.derived_metrics.length
  const dims = model.entities.reduce((a, e) => a + e.dimensions.length, 0)
  const facts = model.entities.filter((e) => e.role === 'fact').length
  const items = [
    { label: 'Entities', value: model.entities.length },
    { label: 'Facts', value: facts },
    { label: 'Measures', value: measures },
    { label: 'Dimensions', value: dims },
    { label: 'Joins', value: model.relationships.length },
  ]
  return (
    <div className="grid grid-cols-5 gap-2.5">
      {items.map((s) => (
        <div key={s.label} className="rounded-xl border border-border bg-card/40 px-3 py-3 text-center">
          <div className="text-[20px] font-semibold text-foreground tabular-nums">{s.value}</div>
          <div className="text-[10.5px] text-muted-foreground/70 uppercase tracking-wide">{s.label}</div>
        </div>
      ))}
    </div>
  )
}

function EntityCard({ entity }: { entity: Entity }) {
  return (
    <div className="rounded-xl border border-border bg-card/50 p-4">
      <div className="flex items-center gap-2 mb-3">
        <span className="text-[14px] font-semibold text-foreground">{entity.name}</span>
        <span className={cn('text-[10px] px-1.5 py-0.5 rounded border font-medium', ROLE_COLORS[entity.role] ?? ROLE_COLORS.bridge)}>
          {entity.role}
        </span>
        {entity.row_count != null && (
          <span className="ml-auto text-[11px] text-muted-foreground/60 tabular-nums">{entity.row_count.toLocaleString()} rows</span>
        )}
      </div>

      {entity.measures.length > 0 && (
        <div className="mb-2.5">
          <Row icon={Sigma} label="Measures" />
          <div className="flex flex-wrap gap-1.5 mt-1">
            {entity.measures.map((m) => (
              <span key={m.name} className="inline-flex items-center gap-1 text-[11.5px] text-foreground/90 bg-muted/30 rounded-md pl-2 pr-1 py-0.5">
                {m.name} <MetricChip type={m.metric_type} />
              </span>
            ))}
          </div>
        </div>
      )}

      {entity.dimensions.length > 0 && (
        <div className="mb-2.5">
          <Row icon={Tag} label="Dimensions" />
          <div className="flex flex-wrap gap-1.5 mt-1">
            {entity.dimensions.map((d) => (
              <span key={d.name} className="text-[11.5px] text-muted-foreground bg-muted/20 rounded-md px-2 py-0.5">{d.name}</span>
            ))}
          </div>
        </div>
      )}

      <div className="flex items-center gap-3 mt-3 pt-2.5 border-t border-border/50 text-[11px] text-muted-foreground/70">
        {entity.time_dimension && <span className="flex items-center gap-1"><Clock size={11} /> {entity.time_dimension.name}</span>}
        {entity.primary_key.length > 0 && <span className="flex items-center gap-1"><Hash size={11} /> {entity.primary_key.join(', ')}</span>}
      </div>
    </div>
  )
}

function MetricChip({ type }: { type: string }) {
  return (
    <span className={cn('text-[9.5px] px-1 py-px rounded border font-medium uppercase tracking-wide', METRIC_COLORS[type] ?? METRIC_COLORS.additive)}>
      {METRIC_LABEL[type] ?? type}
    </span>
  )
}

function Row({ icon: Icon, label }: { icon: React.ElementType; label: string }) {
  return (
    <div className="flex items-center gap-1.5 text-[10.5px] font-semibold text-muted-foreground/60 uppercase tracking-wide">
      <Icon size={11} /> {label}
    </div>
  )
}

function SectionLabel({ icon: Icon, title, count }: { icon: React.ElementType; title: string; count: number }) {
  return (
    <div className="flex items-center gap-2 mb-2.5">
      <Icon size={14} className="text-primary" />
      <h3 className="text-[13px] font-semibold text-foreground">{title}</h3>
      <span className="text-[11px] text-muted-foreground/60">{count}</span>
    </div>
  )
}
