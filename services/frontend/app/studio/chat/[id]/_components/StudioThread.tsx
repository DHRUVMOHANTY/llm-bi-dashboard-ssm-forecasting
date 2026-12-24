'use client'

import { useEffect, useRef } from 'react'
import { Sparkles, User } from 'lucide-react'
import { cn } from '@/shared/utilities/cn'
import type { StudioTurn } from '@/shared/utilities/connectors'

const ACTION_STYLE: Record<string, string> = {
  generate:       'bg-primary/15 text-primary',
  refocus:        'bg-blue-500/15 text-blue-400',
  change_surface: 'bg-violet-500/15 text-violet-400',
  package:        'bg-amber-500/15 text-amber-400',
  switch:         'bg-cyan-500/15 text-cyan-400',
  add_element:    'bg-emerald-500/15 text-emerald-400',
  remove_element: 'bg-red-500/15 text-red-400',
  refine_text:    'bg-pink-500/15 text-pink-400',
  forecast:       'bg-indigo-500/15 text-indigo-400',
  question:       'bg-muted/50 text-muted-foreground',
  undo:           'bg-muted/50 text-muted-foreground',
}

export function StudioThread({ turns, sending, pendingUser }: {
  turns: StudioTurn[]; sending: boolean; pendingUser: string | null
}) {
  const endRef = useRef<HTMLDivElement>(null)
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [turns.length, sending])

  const studioTurns = turns.filter((t) => t.role === 'studio')
  const userTurns = turns.filter((t) => t.role === 'user')

  return (
    <div className="flex-1 overflow-auto px-4 py-4 space-y-4 min-h-0">
      {turns.length === 0 && !pendingUser && (
        <div className="h-full grid place-items-center text-center px-6">
          <div>
            <div className="w-11 h-11 rounded-2xl mx-auto mb-3 grid place-items-center"
                 style={{ background: 'hsl(var(--primary))' }}>
              <Sparkles size={18} className="text-white" />
            </div>
            <p className="text-[14px] font-medium text-foreground">Let's build something</p>
            <p className="text-[12px] text-muted-foreground mt-1">
              Ask for a dashboard, a deck, or the full package — in plain business terms.
            </p>
          </div>
        </div>
      )}

      {turns.map((t) => (t.role === 'user'
        ? <UserBubble key={t.index} text={t.text} />
        : <StudioBubble key={t.index} text={t.reply ?? t.text} action={t.action} />
      ))}

      {pendingUser && <UserBubble text={pendingUser} />}
      {sending && (
        <div className="flex items-center gap-2 text-[12px] text-muted-foreground pl-1">
          <Sparkles size={13} className="text-primary animate-pulse" />
          <span className="flex gap-1">
            <Dot /> <Dot delay="150ms" /> <Dot delay="300ms" />
          </span>
        </div>
      )}
      <div ref={endRef} />
    </div>
  )
}

function UserBubble({ text }: { text: string }) {
  return (
    <div className="flex gap-2.5 justify-end">
      <div className="max-w-[80%] rounded-2xl rounded-tr-sm bg-primary/10 border border-primary/15 px-3.5 py-2 text-[13px] text-foreground">
        {text}
      </div>
      <div className="w-6 h-6 rounded-full bg-muted/60 grid place-items-center shrink-0 mt-0.5">
        <User size={12} className="text-muted-foreground" />
      </div>
    </div>
  )
}

function StudioBubble({ text, action }: { text: string; action?: string | null }) {
  return (
    <div className="flex gap-2.5">
      <div className="w-6 h-6 rounded-full grid place-items-center shrink-0 mt-0.5"
           style={{ background: 'hsl(var(--primary))' }}>
        <Sparkles size={12} className="text-white" />
      </div>
      <div className="max-w-[82%]">
        {action && (
          <span className={cn('inline-block text-[9.5px] font-semibold capitalize tracking-[-0.005em] px-1.5 py-0.5 rounded mb-1',
            ACTION_STYLE[action] ?? 'bg-muted/50 text-muted-foreground')}>
            {action.replace('_', ' ')}
          </span>
        )}
        <div className="rounded-2xl rounded-tl-sm bg-card/70 border border-border px-3.5 py-2 text-[13px] text-foreground/90 leading-relaxed">
          {text}
        </div>
      </div>
    </div>
  )
}

function Dot({ delay = '0ms' }: { delay?: string }) {
  // Aurora motion: a soft staggered pulse, not a bounce (no dated bounce/elastic easing).
  return <span className="w-1.5 h-1.5 rounded-full bg-primary/60 animate-pulse" style={{ animationDelay: delay }} />
}
