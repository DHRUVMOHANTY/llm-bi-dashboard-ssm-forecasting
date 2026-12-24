// Design System — the presentation engine's centralized visual language.
//
// Visuals are an OUTPUT of cognition: this module resolves primitive tokens by the
// active cognition mode + story archetype into a ready-to-spread DesignSystem.
//
//   import { resolveDesignSystem, type DesignSystem } from '@/presentation_engine_v2/design_system'

export { resolveDesignSystem } from './resolve'
export { defaultStyleForTheme, THEME_STYLE_MODE } from './modifiers'
export type { DesignSystem, RevealProps, ChromePolicy, TakeawayMode, BackdropMode } from './resolve'
export type { CognitionMode, Mood, StyleMode } from './modifiers'
export type { TypeRole } from './tokens'
