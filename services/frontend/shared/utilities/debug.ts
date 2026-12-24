'use client'

// ── Aurora · developer affordance flag ───────────────────────────────────────────
// Gates developer-facing UI (quality scores, internal ids, live/runtime overlays,
// degradation notices) so production reads clean and premium WITHOUT deleting anything —
// every affordance still exists for developers. Enable with `?debug` in the URL (any value
// except 0) or `localStorage.aurora_debug = '1'`. Off by default.

import { useEffect, useState } from 'react'

export function isDebugEnabled(): boolean {
  if (typeof window === 'undefined') return false
  try {
    const p = new URLSearchParams(window.location.search)
    if (p.has('debug')) return p.get('debug') !== '0'
    return window.localStorage.getItem('aurora_debug') === '1'
  } catch {
    return false
  }
}

/** Reactive variant for components. Resolves on the client after mount (SSR-safe → false). */
export function useDebug(): boolean {
  const [on, setOn] = useState(false)
  useEffect(() => {
    setOn(isDebugEnabled())
  }, [])
  return on
}
