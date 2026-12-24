import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { DEFAULT_THEME, type ThemeId } from '@/shared/theme_engine/tokens'

interface AppState {
  themeId: ThemeId
  sidebarCollapsed: boolean
  setTheme: (id: ThemeId) => void
  toggleSidebar: () => void
}

export const useAppStore = create<AppState>()(
  persist(
    (set) => ({
      themeId: DEFAULT_THEME,
      sidebarCollapsed: false,
      setTheme: (id) => set({ themeId: id }),
      toggleSidebar: () =>
        set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),
    }),
    { name: 'aibi-app' }
  )
)
