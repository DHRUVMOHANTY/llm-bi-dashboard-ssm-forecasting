// DS V3 — single source of truth for the EDITOR CHROME accent.
//
// The inspectors, mode/add controls and design buttons are the app's editing shell (always a
// dark panel, independent of the artifact's own theme). Their selection accent used to be the
// literal `#8b5cf6` copied across ~8 files; centralising it here means the editor's accent is
// one edit, not a find-and-replace. Artifact surfaces still use their own theme tokens — this
// is ONLY for the editor frame.

export const EDIT_ACCENT = '#8b5cf6'
export const EDIT_ACCENT_SOFT = '#a78bfa'
export const EDIT_ACCENT_BG = 'rgba(139,92,246,0.14)'
export const EDIT_ACCENT_BG_STRONG = 'rgba(139,92,246,0.18)'

export const EDIT_BORDER_IDLE = '#2a2d36'
export const EDIT_BORDER_ACTIVE = `1px solid ${EDIT_ACCENT}`
export const EDIT_BORDER_IDLE_1PX = `1px solid ${EDIT_BORDER_IDLE}`
