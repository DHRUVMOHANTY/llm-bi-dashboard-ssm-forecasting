// ── Surface Editor · Effective-deck resolver ──────────────────────────────────────
//
// Composes (generated deck + editor overrides) → effective deck, then RE-DERIVES the
// position-dependent visual cognition (pacing role) so reordering / duplicating /
// removing slides keeps the narrative arc intact. This is the single seam through which
// edits reach rendering — components never read overrides directly.

import type { PresentationSchema, SlideSchema, PacingRole } from '@/shared/schema_types/presentation'
import type { DeckEdits, SlideInstance, SlidePatch } from './editorStore'

/** Base instance order from the generated deck (used before any structural edit). */
export function baseInstances(schema: PresentationSchema): SlideInstance[] {
  return schema.slides.map((s) => ({ instanceId: s.id, sourceId: s.id }))
}

// Mirror of the backend visual_intelligence._pacing_role — keeps pacing correct after edits.
function pacingFor(type: string, pos: number, total: number): PacingRole {
  if (type === 'stat') return 'climax'
  if (pos === 0 || type === 'hero') return 'open'
  if (pos >= total - 1 || type === 'summary') return 'close'
  if (type === 'narrative' || type === 'insight') return 'breather'
  return 'build'
}

// Fields that are string[] on the schema — edited as newline-separated text.
const ARRAY_FIELDS = new Set(['points', 'highlights', 'nextSteps'])

// Set a (possibly nested, e.g. "insights.0.text") path, cloning along the way so the
// original generated schema is never mutated.
function setPath(root: any, path: string, value: unknown) {
  const parts = path.split('.')
  let cur = root
  for (let i = 0; i < parts.length - 1; i++) {
    const k: any = /^\d+$/.test(parts[i]) ? Number(parts[i]) : parts[i]
    const child = cur[k]
    cur[k] = Array.isArray(child) ? child.slice() : { ...(child ?? {}) }
    cur = cur[k]
  }
  const last: any = /^\d+$/.test(parts[parts.length - 1]) ? Number(parts[parts.length - 1]) : parts[parts.length - 1]
  cur[last] = value
}

function applyPatch(slide: SlideSchema, patch: SlidePatch | undefined, instanceId: string): SlideSchema {
  // Always rewrite id to the instance id so duplicated slides get unique React keys.
  const out: any = { ...slide, id: instanceId }
  if (!patch) return out
  if (patch.layout !== undefined) out.layout = patch.layout
  if (patch.chartType !== undefined && out.type === 'chart') out.chartType = patch.chartType
  if (patch.fields) {
    for (const [key, value] of Object.entries(patch.fields)) {
      if (key.includes('.')) setPath(out, key, value)                // nested item field
      else if (ARRAY_FIELDS.has(key)) out[key] = value.split('\n').map((l) => l.trim()).filter(Boolean)
      else out[key] = value
    }
  }
  return out
}

export function resolveEffectiveDeck(
  schema: PresentationSchema,
  edits: DeckEdits | undefined,
): PresentationSchema {
  const order = edits?.order ?? baseInstances(schema)
  const sourceById = new Map(schema.slides.map((s) => [s.id, s]))
  const added = edits?.added ?? {}

  const slides: SlideSchema[] = []
  for (const inst of order) {
    const src = sourceById.get(inst.sourceId) ?? added[inst.sourceId]   // generated or user-inserted
    if (!src) continue
    slides.push(applyPatch(src, edits?.patches[inst.instanceId], inst.instanceId))
  }

  // Re-derive position-dependent pacing on the effective order.
  const total = slides.length
  const rederived = slides.map((s, i) => {
    const vi = (s as any).visualIntent
    if (!vi) return s
    return { ...s, visualIntent: { ...vi, pacingRole: pacingFor(s.type, i, total) } }
  })

  return { ...schema, slides: rederived, slideCount: total }
}
