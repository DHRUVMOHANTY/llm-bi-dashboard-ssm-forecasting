'use client'

// Dashboard design control — a trigger + slide-in panel that live-switches the app's
// dashboard theme. setTheme re-injects CSS variables via ThemeProvider; every widget
// restyles instantly, no reload.

import { useState } from 'react'
import { Palette } from 'lucide-react'
import { DesignPanel, PanelSection } from '@/shared/design_editor/DesignPanel'
import { ThemePicker, type ThemeSwatch } from '@/shared/design_editor/ThemePicker'
import { ModeSelector, type ModeOption } from '@/shared/design_editor/ModeSelector'
import { Slider, Toggle } from '@/shared/design_editor/Controls'
import { useAppStore } from '@/dashboard_v2/store/appStore'
import { useDashboardControls } from '@/dashboard_v2/design/dashboardControls'
import { DASHBOARD_VISUAL_MODE_LIST } from '@/dashboard_v2/design/visualModes'
import { DASHBOARD_THEME_LIST, getDashboardTheme, type ThemeId } from '@/shared/theme_engine/registry'

const SWATCHES: ThemeSwatch[] = DASHBOARD_THEME_LIST.map((m) => {
  const t = getDashboardTheme(m.id)
  return { id: m.id, label: m.label, description: m.description, bg: t.color.background, accent: t.color.primary, fg: t.color.foreground, isDark: t.meta.isDark }
})

const MODE_OPTIONS: ModeOption[] = DASHBOARD_VISUAL_MODE_LIST.map((m) => ({ id: m.id, label: m.label, description: m.description }))

export function DashboardDesignButton() {
  const [open, setOpen] = useState(false)
  const themeId = useAppStore((s) => s.themeId)
  const setTheme = useAppStore((s) => s.setTheme)
  const visualMode = useDashboardControls((s) => s.visualMode)
  const setVisualMode = useDashboardControls((s) => s.setVisualMode)
  const densityBoost = useDashboardControls((s) => s.densityBoost)
  const setDensityBoost = useDashboardControls((s) => s.setDensityBoost)
  const storyOverlays = useDashboardControls((s) => s.storyOverlays)
  const setStoryOverlays = useDashboardControls((s) => s.setStoryOverlays)

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        title="Design system"
        className="flex items-center gap-1.5 text-xs px-2 py-0.5 rounded border border-border text-muted-foreground hover:text-foreground hover:border-primary/40 transition-colors"
      >
        <Palette size={12} />
        Design
      </button>

      <DesignPanel open={open} onClose={() => setOpen(false)} title="Design System" subtitle="Theme · visual identity">
        <PanelSection label="Theme" hint="applies to all dashboards">
          <ThemePicker themes={SWATCHES} current={themeId} onSelect={(id) => setTheme(id as ThemeId)} />
        </PanelSection>

        <PanelSection label="Visual mode" hint={visualMode ?? 'auto'}>
          <ModeSelector
            options={MODE_OPTIONS}
            current={visualMode}
            onSelect={(id) => setVisualMode(id as typeof visualMode)}
            autoHint="balanced default"
          />
        </PanelSection>

        <PanelSection label="Fine tuning">
          <Slider
            label="Density"
            value={densityBoost}
            min={0.6}
            max={1.6}
            step={0.05}
            onChange={setDensityBoost}
            format={(v) => `${Math.round(v * 100)}%`}
          />
          <div style={{ height: 10 }} />
          <Toggle
            label="Chart storytelling"
            description="Peak / trend overlays on charts"
            checked={storyOverlays}
            onChange={setStoryOverlays}
          />
        </PanelSection>
      </DesignPanel>
    </>
  )
}
