'use client'

import { AlertTriangle } from 'lucide-react'

/**
 * Governance quarantine banner.
 *
 * The backend Governance Gate (governance_gate/) fails CLOSED: when a package cannot be made
 * cross-surface consistent, it strips the contradictory narrative to an honest skeleton and
 * stamps `quarantined: true` + `governanceNotice`. This banner is how an executive learns that
 * the auto-narrative was withheld — the surface they're reading is verified figures only, not a
 * confident story the system couldn't stand behind.
 */
interface GovernanceNoticeData {
  headline?: string
  message?: string
  reason?: string
  consistencyScore?: number
}

interface SurfaceLike {
  quarantined?: boolean
  governanceNotice?: GovernanceNoticeData
}

export function GovernanceNotice({ schema, className = '' }: { schema?: SurfaceLike; className?: string }) {
  if (!schema?.quarantined || !schema.governanceNotice) return null
  const n = schema.governanceNotice
  return (
    <div
      role="alert"
      className={`flex items-start gap-3 rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 ${className}`}
    >
      <AlertTriangle size={18} className="mt-0.5 shrink-0 text-amber-500" />
      <div className="min-w-0">
        <p className="text-sm font-semibold text-amber-200">
          {n.headline || 'Verified figures only'}
        </p>
        <p className="mt-0.5 text-xs leading-relaxed text-amber-100/80">{n.message}</p>
        {(n.reason || typeof n.consistencyScore === 'number') && (
          <p className="mt-1 text-[11px] text-amber-100/55">
            {typeof n.consistencyScore === 'number' && `Consistency ${n.consistencyScore}/100. `}
            {n.reason}
          </p>
        )}
      </div>
    </div>
  )
}
