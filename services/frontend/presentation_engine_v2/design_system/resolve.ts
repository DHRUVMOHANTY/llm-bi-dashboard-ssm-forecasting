// ── Design System · Resolver ──────────────────────────────────────────────────────
//
// Composes primitives (tokens.ts) × modifiers (cognition + archetype) × theme colors
// into a single resolved DesignSystem object that slide components spread directly:
//
//     <h2 style={{ ...ds.type.h2, color: t.foreground }}>…
//     style={{ padding: `${ds.space.slideTop}px ${ds.space.slidePadX}px` }}
//
// Resolution is pure + cached (keyed on theme+mode+archetype), so it is safe to call
// per render — it never recomputes on an interaction tick.

import type { CSSProperties } from 'react'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import {
  TYPE_RAMP, FIXED_SIZE_ROLES, SPACE, RADIUS, SHADOW_DARK, SHADOW_LIGHT,
  ACCENT_BAR_H, FOOTER_H, EASE, DUR, STAGGER,
  type TypeRole, type SpaceToken, type RadiusToken, type ShadowToken,
} from './tokens'
import {
  getDensityScale, getArchetypeStyle, composeScale, getStyleMode,
  type CognitionMode, type Mood, type StyleMode,
} from './modifiers'
import { applyTypeConsistency, applySpaceConsistency } from './consistency'
import { getFontPreset } from './fonts'

export interface RevealProps {
  initial: { opacity: number; y?: number }
  animate: { opacity: number; y?: number }
  transition: { duration: number; delay: number; ease: readonly number[] }
}

// ── Chrome policy (DS V3 — "Style owns chrome") ─────────────────────────────────────
// The structural decoration around a slide — the top accent bar, the per-slide footer,
// and the "so what / action" takeaway band — is NOT a per-component constant. It is a
// property of the communication REGISTER (the style mode). A sparse keynote carries no
// stamped band; a consulting deck annotates its evidence and numbers its pages. Centralising
// this kills the "every slide wears the same costume" template tell.

export type TakeawayMode = 'band' | 'off'

// How dramatic the slide backdrop is. `cinematic` = spotlight + mood mesh + vignette + grain
// (a keynote glows); `analytical` = a calm, faint spotlight + grid (board register); `flat` =
// just the surface + a quiet grid (consulting/operational — no drama). Previously every slide
// got the full cinematic treatment, so the deck wore one uniform mood — the monotony tell.
export type BackdropMode = 'cinematic' | 'analytical' | 'flat'

export interface ChromePolicy {
  /** top accent bar on content (non-cover) slides */
  accentBar: boolean
  /** per-slide footer rule + page number on content slides */
  slideFooter: boolean
  /** whether the so-what/action takeaway renders (and only ever on evidence slides) */
  takeaway: TakeawayMode
  /** how dramatic the per-slide backdrop is (consumed by resolveSlideBackground) */
  backdrop: BackdropMode
}

function resolveChrome(styleMode: StyleMode | null): ChromePolicy {
  switch (styleMode) {
    case 'keynote':
    case 'investor':
      // Sparse, one-idea-per-slide registers: the headline carries the point. No stamped
      // caption band, no per-slide chrome — and the backdrop is allowed to be cinematic.
      return { accentBar: false, slideFooter: false, takeaway: 'off', backdrop: 'cinematic' }
    case 'consulting':
    case 'operational':
      // Analytical registers annotate their evidence, number their pages, and sit on a flat,
      // distraction-free surface (no spotlight drama).
      return { accentBar: false, slideFooter: true, takeaway: 'band', backdrop: 'flat' }
    case 'boardroom':
    default:
      // Neutral default: drop per-slide accent bars + footers (chrome belongs on the cover /
      // dividers, not every page), keep an evidence-only takeaway caption, and calm the
      // backdrop to a restrained analytical wash rather than full cinematic on every slide.
      return { accentBar: false, slideFooter: false, takeaway: 'band', backdrop: 'analytical' }
  }
}

export interface DesignSystem {
  // resolved typography — spread onto any text element
  type: Record<TypeRole, CSSProperties>
  // resolved spacing (px), radii (px), shadows (css)
  space: Record<SpaceToken, number>
  radius: Record<RadiusToken, number>
  shadow: Record<ShadowToken, string>
  // pixel-stable chrome
  accentBarH: number
  footerH: number
  // motion tokens + a framer-motion reveal helper
  motion: {
    ease: typeof EASE
    dur: { fast: number; base: number; slow: number }
    stagger: number
    reveal: (delay?: number, y?: number) => RevealProps
  }
  // gradient-clipped text (for hero numbers / accents)
  gradientText: (gradient?: string) => CSSProperties
  // story register, for components that want to flex copy/emphasis
  mood: Mood
  accentShift: string | null
  mode: CognitionMode
  /** style-mode shift added to each slide's cinematicLevel (consumed by visual_cognition) */
  cinematicBias: number
  styleMode: StyleMode | null
  /** structural chrome decisions owned by the style register (DS V3) */
  chrome: ChromePolicy
  /** true when the consistency engine had to clamp a token back to safe bounds */
  guarded: boolean
}

interface ResolveInput {
  theme: SlideTheme
  mode?: CognitionMode | string
  archetype?: string
  /** user-chosen communication register (boardroom/keynote/consulting/…) */
  styleMode?: StyleMode | string | null
  /** manual cinematic trim added on top of the style mode's bias (-0.3..0.3) */
  cinematicBoost?: number
  /** typography identity override (heading/body pairing) */
  fontPreset?: string | null
}

const _cache = new Map<string, DesignSystem>()

export function resolveDesignSystem({ theme, mode, archetype, styleMode, cinematicBoost = 0, fontPreset }: ResolveInput): DesignSystem {
  const m: CognitionMode = (mode as CognitionMode) in DENSITY_KEYS ? (mode as CognitionMode) : 'medium'
  const boost = Math.round(cinematicBoost * 20) / 20  // quantize to slider step for cache stability
  const key = `${theme.id}|${m}|${archetype ?? '_'}|${styleMode ?? '_'}|${boost}|${fontPreset ?? '_'}`
  const hit = _cache.get(key)
  if (hit) return hit

  const density = getDensityScale(m)
  const arche = getArchetypeStyle(archetype)
  const style = getStyleMode(styleMode)
  // Compose cognition × archetype × style mode — all three are ScaleSets.
  const scale = composeScale(composeScale(density, arche.scale), style.scale)

  // ── Typography ──
  // A font preset (if chosen) overrides the theme's heading/body families.
  const fp = getFontPreset(fontPreset)
  const headingFamily = fp?.heading ?? theme.fontHeading
  const bodyFamily = fp?.body ?? theme.fontBody
  const type = {} as Record<TypeRole, CSSProperties>
  for (const role of Object.keys(TYPE_RAMP) as TypeRole[]) {
    const { __family, fontSize, ...rest } = TYPE_RAMP[role]
    const family = __family === 'heading' ? headingFamily : bodyFamily
    const size = typeof fontSize === 'number' && !FIXED_SIZE_ROLES.has(role)
      ? Math.round(fontSize * scale.type)
      : fontSize
    type[role] = { fontFamily: family, fontSize: size, ...rest }
  }

  // ── Spacing / radius / shadow ──
  const space = {} as Record<SpaceToken, number>
  for (const tk of Object.keys(SPACE) as SpaceToken[]) {
    space[tk] = Math.round(SPACE[tk] * scale.space)
  }
  const radius = {} as Record<RadiusToken, number>
  for (const tk of Object.keys(RADIUS) as RadiusToken[]) {
    radius[tk] = tk === 'pill' ? RADIUS.pill : Math.round(RADIUS[tk] * scale.radius)
  }
  const shadow = theme.isDark ? SHADOW_DARK : SHADOW_LIGHT

  // ── Visual consistency guarantee ──
  // Clamp the resolved tokens so no combination of theme × cognition × archetype ×
  // style mode × user trim can break readable typography, hierarchy or breathing room.
  const typeGuarded = applyTypeConsistency(type)
  const spaceGuarded = applySpaceConsistency(space)

  // ── Motion ──
  const dur = {
    fast: round2(DUR.fast * scale.motion),
    base: round2(DUR.base * scale.motion),
    slow: round2(DUR.slow * scale.motion),
  }
  const reveal = (delay = 0, y = 16): RevealProps => ({
    initial: { opacity: 0, y },
    animate: { opacity: 1, y: 0 },
    transition: { duration: dur.base, delay, ease: EASE.out },
  })

  const gradientText = (gradient?: string): CSSProperties => ({
    background: gradient ?? theme.accentGradient,
    WebkitBackgroundClip: 'text',
    backgroundClip: 'text',
    WebkitTextFillColor: 'transparent',
  })

  const ds: DesignSystem = {
    type,
    space,
    radius,
    shadow,
    accentBarH: ACCENT_BAR_H,
    footerH: FOOTER_H,
    motion: { ease: EASE, dur, stagger: round2(STAGGER * scale.motion), reveal },
    gradientText,
    mood: arche.mood,
    accentShift: arche.accentShift,
    mode: m,
    cinematicBias: style.cinematicBias + boost,
    styleMode: (styleMode as StyleMode) ?? null,
    chrome: resolveChrome((styleMode as StyleMode) ?? null),
    guarded: typeGuarded || spaceGuarded,
  }
  _cache.set(key, ds)
  return ds
}

const DENSITY_KEYS: Record<string, true> = { minimal: true, medium: true, detailed: true }
const round2 = (n: number) => Math.round(n * 100) / 100
