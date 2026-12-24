// ── Visual Consistency Engine ─────────────────────────────────────────────────────
//
// The cognition-safe GUARANTEE. Customization (theme × cognition × archetype × style ×
// user trims) can push tokens toward extremes — this pure layer clamps the RESOLVED
// tokens so executive-grade quality holds no matter what the user dials:
//
//   • readable typography  — every role has a hard minimum size
//   • intact hierarchy     — headings stay decisively larger than body
//   • breathable layout    — spacing never collapses to the edge
//   • legible text          — foreground meets a WCAG contrast floor vs the background
//
// Runs at resolve time (memoized), never per frame.

import type { CSSProperties } from 'react'
import type { TypeRole, SpaceToken } from './tokens'

// ── Typography floors (px @ native canvas) — below this is unreadable on a slide ──
const TYPE_FLOORS: Partial<Record<TypeRole, number>> = {
  display: 64, h1: 34, h2: 22, h3: 16, quote: 17,
  lead: 15, body: 13, bodyStrong: 13, caption: 11, micro: 10, label: 10,
  kpiValue: 26, kpiValueLg: 42, index: 18,
}

// ── Spacing floors (px) — content must not kiss the slide edge ──
const SPACE_FLOORS: Partial<Record<SpaceToken, number>> = {
  slidePadX: 40, heroPadX: 56, slideTop: 22, slideBottom: 20,
  cardPadX: 14, cardPadY: 12, sectionGap: 14, cardGap: 8,
}

// Hierarchy: each heading must stay at least this × the body size.
const HIERARCHY_MIN_RATIO: Partial<Record<TypeRole, number>> = {
  h1: 2.6, h2: 1.5, h3: 1.15, lead: 1.12,
}

/** Clamp every type role to its readable floor + keep the hierarchy decisive. */
export function applyTypeConsistency(type: Record<TypeRole, CSSProperties>): boolean {
  let clamped = false

  for (const role of Object.keys(type) as TypeRole[]) {
    const floor = TYPE_FLOORS[role]
    const size = type[role].fontSize
    if (typeof size === 'number' && floor && size < floor) {
      type[role] = { ...type[role], fontSize: floor }
      clamped = true
    }
  }

  // Hierarchy pass — headings must dominate body even after heavy compression.
  const body = type.body.fontSize
  if (typeof body === 'number') {
    for (const role of Object.keys(HIERARCHY_MIN_RATIO) as TypeRole[]) {
      const minSize = Math.round(body * (HIERARCHY_MIN_RATIO[role] as number))
      const cur = type[role].fontSize
      if (typeof cur === 'number' && cur < minSize) {
        type[role] = { ...type[role], fontSize: minSize }
        clamped = true
      }
    }
  }
  return clamped
}

/** Clamp spacing tokens to their floors so layouts keep breathing. */
export function applySpaceConsistency(space: Record<SpaceToken, number>): boolean {
  let clamped = false
  for (const token of Object.keys(space) as SpaceToken[]) {
    const floor = SPACE_FLOORS[token]
    if (floor && space[token] < floor) {
      space[token] = floor
      clamped = true
    }
  }
  return clamped
}

// ── Contrast (WCAG 2.1) ─────────────────────────────────────────────────────────

function parseHex(hex: string): [number, number, number] | null {
  if (!hex || hex[0] !== '#') return null
  let h = hex.slice(1)
  if (h.length === 3) h = h.split('').map((c) => c + c).join('')
  if (h.length !== 6) return null
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)]
}

const toHex = (r: number, g: number, b: number) =>
  '#' + [r, g, b].map((v) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('')

function relLuminance([r, g, b]: [number, number, number]): number {
  const lin = [r, g, b].map((v) => {
    const s = v / 255
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
}

export function contrastRatio(a: string, b: string): number {
  const ca = parseHex(a)
  const cb = parseHex(b)
  if (!ca || !cb) return 21
  const la = relLuminance(ca)
  const lb = relLuminance(cb)
  const [hi, lo] = la > lb ? [la, lb] : [lb, la]
  return (hi + 0.05) / (lo + 0.05)
}

const mix = (c: [number, number, number], t: [number, number, number], amt: number): [number, number, number] =>
  [c[0] + (t[0] - c[0]) * amt, c[1] + (t[1] - c[1]) * amt, c[2] + (t[2] - c[2]) * amt]

/**
 * Ensure a foreground color reads against a background at `min` contrast. If it
 * already passes, returns it unchanged; otherwise blends it toward black/white
 * (whichever the background calls for) just far enough to clear the bar — preserving
 * as much of the original hue as possible.
 */
export function ensureReadable(fg: string, bg: string, min = 4.5): string {
  const cfg = parseHex(fg)
  const cbg = parseHex(bg)
  if (!cfg || !cbg) return fg
  if (contrastRatio(fg, bg) >= min) return fg

  const target: [number, number, number] = relLuminance(cbg) > 0.45 ? [10, 10, 10] : [255, 255, 255]
  // Binary search the smallest blend toward target that meets the contrast floor.
  let lo = 0, hi = 1, best = target
  for (let i = 0; i < 12; i++) {
    const mid = (lo + hi) / 2
    const cand = mix(cfg, target, mid)
    if (contrastRatio(toHex(...cand), bg) >= min) { best = cand; hi = mid }
    else lo = mid
  }
  return toHex(...best)
}
