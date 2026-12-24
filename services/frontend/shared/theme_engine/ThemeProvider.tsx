'use client'

import { createContext, useContext, useEffect } from 'react'
import { useAppStore } from '@/dashboard_v2/store/appStore'
import { ThemeLoader } from './loader'
import { getDashboardTheme, type ThemeId } from './registry'
import type { AppTheme } from './schema'

interface ThemeContextValue {
  themeId: ThemeId
  theme: AppTheme
  setTheme: (id: ThemeId) => void
  isDark: boolean
  /** Convenience accessor — theme.chart.palette */
  chartPalette: string[]
}

const ThemeContext = createContext<ThemeContextValue | null>(null)

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const { themeId, setTheme } = useAppStore()
  const theme = getDashboardTheme(themeId)

  useEffect(() => {
    ThemeLoader.inject(theme)
  }, [theme])

  return (
    <ThemeContext.Provider
      value={{
        themeId,
        theme,
        setTheme,
        isDark: theme.meta.isDark,
        chartPalette: theme.chart.palette,
      }}
    >
      {children}
    </ThemeContext.Provider>
  )
}

export function useTheme() {
  const ctx = useContext(ThemeContext)
  if (!ctx) throw new Error('useTheme must be used inside ThemeProvider')
  return ctx
}
