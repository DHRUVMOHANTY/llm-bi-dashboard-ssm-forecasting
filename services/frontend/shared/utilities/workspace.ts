// Unified AI Workspace (Phase 23 slice 6) — remember the user's most recent studio
// session so the sidebar "AI Workspace" entry resumes the same conversation instead of
// starting a parallel one. Client-only; safely no-ops during SSR.

const KEY = 'aibi:lastStudioSession'

export function rememberSession(id: string): void {
  try { localStorage.setItem(KEY, id) } catch { /* SSR / private mode */ }
}

export function lastSession(): string | null {
  try { return localStorage.getItem(KEY) } catch { return null }
}

export function clearSession(): void {
  try { localStorage.removeItem(KEY) } catch { /* noop */ }
}
