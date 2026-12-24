import type { ConnectionConfig } from './connectors'

/**
 * Client-side recent connections (localStorage). A lightweight stand-in for the
 * server-side connection registry that the governance slice will own. Passwords are
 * deliberately NOT persisted — a saved SQL connection re-prompts for its secret.
 */

const KEY = 'aibi.savedConnections.v1'
const MAX = 8

export interface SavedConnection {
  id: string
  label: string
  config: ConnectionConfig   // password stripped
  savedAt: number
}

function read(): SavedConnection[] {
  if (typeof window === 'undefined') return []
  try {
    const raw = window.localStorage.getItem(KEY)
    return raw ? (JSON.parse(raw) as SavedConnection[]) : []
  } catch {
    return []
  }
}

function write(items: SavedConnection[]): void {
  try { window.localStorage.setItem(KEY, JSON.stringify(items.slice(0, MAX))) } catch { /* quota */ }
}

function signature(c: ConnectionConfig): string {
  return [c.kind, c.file_path ?? '', c.database ?? '', c.host ?? '', c.port ?? ''].join('|')
}

function labelFor(c: ConnectionConfig): string {
  if (c.display_name) return c.display_name
  if (c.file_path) return c.file_path.split(/[\\/]/).pop() || c.file_path
  if (c.database) return `${c.kind} · ${c.database}`
  if (c.host) return `${c.kind} · ${c.host}`
  return c.kind
}

export const savedConnections = {
  list: (): SavedConnection[] => read().sort((a, b) => b.savedAt - a.savedAt),

  save: (config: ConnectionConfig): void => {
    const { password, ...safe } = config            // never persist secrets
    const sig = signature(config)
    const items = read().filter((s) => signature(s.config) !== sig)
    items.unshift({ id: sig, label: labelFor(config), config: safe, savedAt: Date.now() })
    write(items)
  },

  remove: (id: string): void => {
    write(read().filter((s) => s.id !== id))
  },
}
