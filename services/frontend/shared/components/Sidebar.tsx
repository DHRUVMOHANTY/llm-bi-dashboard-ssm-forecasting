'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { Database, FolderOpen, LayoutDashboard, MessagesSquare, MonitorPlay, Plug, Settings } from 'lucide-react'
import { cn } from '@/shared/utilities/cn'

// DS v2 brand mark — a flat geometric monogram (ascending bars), no AI-sparkle, no gradient.
function BrandMark() {
  return (
    <div className="w-8 h-8 rounded-md bg-primary flex items-center justify-center shrink-0">
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden>
        <rect x="1.5" y="9" width="3" height="5.5" rx="1" fill="white" />
        <rect x="6.5" y="5.5" width="3" height="9" rx="1" fill="white" />
        <rect x="11.5" y="2" width="3" height="12.5" rx="1" fill="white" fillOpacity="0.8" />
      </svg>
    </div>
  )
}

// Phase 23 slice 6 — the conversational workspace is the single front door; Dashboards /
// Presentations are surfaces it produces (kept as libraries to browse past outputs).
// Phase 25 — Workspace added as unified artifact library.
const PRIMARY_NAV = [
  { label: 'AI Workspace',  icon: MessagesSquare,  href: '/studio' },
  { label: 'Data Sources',  icon: Plug,            href: '/data' },
  { label: 'Datasets',      icon: Database,        href: '/datasets' },
  { label: 'Workspace',     icon: FolderOpen,      href: '/workspace' },
  { label: 'Dashboards',    icon: LayoutDashboard, href: '/dashboard' },
  { label: 'Presentations', icon: MonitorPlay,     href: '/presentations' },
]

interface NavItemProps {
  label: string
  icon: React.ElementType
  href: string
  disabled?: boolean
  active?: boolean
}

function NavItem({ label, icon: Icon, href, disabled, active }: NavItemProps) {
  return (
    <Link
      href={disabled ? '#' : href}
      aria-disabled={disabled}
      className={cn(
        'group relative flex items-center gap-3 px-3 py-2.5 rounded-lg text-[13px] transition-colors duration-150 ease-out select-none',
        disabled && 'pointer-events-none opacity-35',
        active
          ? 'bg-primary/[0.09] text-primary font-medium'
          : 'text-muted-foreground hover:text-foreground hover:bg-muted/40',
      )}
    >
      {/* active accent bar */}
      <span
        className={cn(
          'absolute left-0 top-1/2 -translate-y-1/2 w-[3px] rounded-full bg-primary transition-[height,opacity] duration-200 ease-out',
          active ? 'h-5 opacity-100' : 'h-0 opacity-0',
        )}
      />
      <Icon size={16} strokeWidth={active ? 2.2 : 1.8} className="shrink-0" />
      {label}
    </Link>
  )
}

export function Sidebar() {
  const pathname = usePathname()
  const isActive = (href: string) =>
    pathname === href || (href !== '/' && pathname.startsWith(href + '/'))

  return (
    <aside className="w-[236px] shrink-0 flex flex-col border-r border-border h-full bg-secondary">
      {/* Brand */}
      <div className="flex items-center gap-2.5 px-4 h-14 border-b border-border shrink-0">
        <BrandMark />
        <span className="text-[14px] font-semibold text-foreground tracking-tight leading-none">
          Analytics
        </span>
      </div>

      {/* Primary navigation */}
      <nav className="flex-1 px-2.5 py-4 space-y-1 overflow-y-auto">
        <p className="px-3 mb-2 text-[11px] font-semibold text-muted-foreground/60 tracking-[-0.005em]">
          Workspace
        </p>
        {PRIMARY_NAV.map((item) => (
          <NavItem key={item.href} {...item} active={isActive(item.href)} />
        ))}
      </nav>

      {/* Footer */}
      <div className="px-2.5 py-3 border-t border-border">
        <NavItem label="Settings" icon={Settings} href="/settings" disabled />
      </div>
    </aside>
  )
}
