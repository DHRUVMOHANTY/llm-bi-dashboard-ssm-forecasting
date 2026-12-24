// The studio segment already provides the app shell (one sidebar) via app/studio/layout.
// This nested layout must NOT render AppShell again, or the route gets two sidebars
// (Phase 23 fix). Pass children straight through.
export default function StudioChatLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>
}
