'use client'

import { Suspense } from 'react'
import { useSearchParams } from 'next/navigation'
import { Sidebar } from './Sidebar'

interface AppShellProps {
  children: React.ReactNode
}

function Shell({ children }: AppShellProps) {
  // `?embed=1` renders the page chrome-free so it can be previewed inside the
  // AI Studio canvas (an iframe) without a nested sidebar.
  const embed = useSearchParams().get('embed') === '1'
  return (
    <div className="flex h-screen bg-background overflow-hidden">
      {!embed && <Sidebar />}
      <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden">
        {children}
      </div>
    </div>
  )
}

export function AppShell({ children }: AppShellProps) {
  return (
    <Suspense fallback={<div className="h-screen bg-background" />}>
      <Shell>{children}</Shell>
    </Suspense>
  )
}
