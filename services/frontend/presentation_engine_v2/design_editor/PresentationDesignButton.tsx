'use client'

// Presentation design control — a trigger + slide-in panel that live-switches the
// deck's theme. The override flows through getSlideTheme → ds → rendering; no reload.

import { useState } from 'react'
import { Palette } from 'lucide-react'
import { DesignPanel, PanelSection } from '@/shared/design_editor/DesignPanel'
import { ThemePicker, type ThemeSwatch } from '@/shared/design_editor/ThemePicker'
import { ModeSelector, type ModeOption } from '@/shared/design_editor/ModeSelector'
import { Slider, Toggle } from '@/shared/design_editor/Controls'
import { usePresentationControls } from './controlsStore'
import { EDIT_ACCENT_SOFT, EDIT_BORDER_ACTIVE } from '@/shared/design_editor/editorTokens'
import { STYLE_MODE_LIST } from '@/presentation_engine_v2/design_system/modifiers'
import { FONT_PRESETS } from '@/presentation_engine_v2/design_system/fonts'
import { COLOR_GRADES } from './colorGrades'
import { Check } from 'lucide-react'
import {
  SLIDE_THEME_LIST, getSlideTheme, DEFAULT_SLIDE_THEME_ID, type PresentationThemeId,
} from '@/presentation_engine_v2/themes'

const SWATCHES: ThemeSwatch[] = SLIDE_THEME_LIST.map((m) => {
  const t = getSlideTheme(m.id)
  return { id: m.id, label: m.label, description: m.description, bg: t.background, accent: t.accent, fg: t.foreground, isDark: t.isDark }
})

const STYLE_OPTIONS: ModeOption[] = STYLE_MODE_LIST.map((m) => ({ id: m.id, label: m.label, description: m.description }))

export function PresentationDesignButton({ generatedThemeId }: { generatedThemeId?: string }) {
  const [open, setOpen] = useState(false)
  const themeOverride = usePresentationControls((s) => s.themeOverride)
  const setThemeOverride = usePresentationControls((s) => s.setThemeOverride)
  const styleMode = usePresentationControls((s) => s.styleMode)
  const setStyleMode = usePresentationControls((s) => s.setStyleMode)
  const cinematicBoost = usePresentationControls((s) => s.cinematicBoost)
  const setCinematicBoost = usePresentationControls((s) => s.setCinematicBoost)
  const storyOverlays = usePresentationControls((s) => s.storyOverlays)
  const setStoryOverlays = usePresentationControls((s) => s.setStoryOverlays)
  const fontPreset = usePresentationControls((s) => s.fontPreset)
  const setFontPreset = usePresentationControls((s) => s.setFontPreset)
  const accentGrade = usePresentationControls((s) => s.accentGrade)
  const setAccentGrade = usePresentationControls((s) => s.setAccentGrade)

  const current = themeOverride ?? (generatedThemeId as PresentationThemeId) ?? DEFAULT_SLIDE_THEME_ID

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        title="Design system"
        style={{ width: 30, height: 30, display: 'flex', alignItems: 'center', justifyContent: 'center', borderRadius: 8, background: 'none', border: 'none', color: open ? EDIT_ACCENT_SOFT : '#888', cursor: 'pointer' }}
      >
        <Palette size={15} />
      </button>

      <DesignPanel open={open} onClose={() => setOpen(false)} title="Design System" subtitle="Theme · visual identity">
        <PanelSection label="Theme" hint={themeOverride ? 'custom' : 'auto (generated)'}>
          <ThemePicker
            themes={SWATCHES}
            current={current}
            onSelect={(id) =>
              // Re-selecting the generated theme clears the override (back to auto).
              setThemeOverride(id === generatedThemeId ? null : (id as PresentationThemeId))
            }
          />
        </PanelSection>

        <PanelSection label="Accent" hint={accentGrade ?? 'theme default'}>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
            {/* Theme default swatch */}
            <button
              onClick={() => setAccentGrade(null)}
              title="Theme default"
              style={{ width: 30, height: 30, borderRadius: '50%', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center',
                // 'Theme default' = the theme's own accent (solid), not a rainbow conic (AI tell).
                background: '#0C5B52',
                border: accentGrade === null ? '2px solid #fff' : '2px solid #2a2d36' }}
            >
              {accentGrade === null && <Check size={13} color="#0a0a0a" />}
            </button>
            {COLOR_GRADES.map((g) => {
              const active = accentGrade === g.id
              return (
                <button
                  key={g.id}
                  onClick={() => setAccentGrade(g.id)}
                  title={g.label}
                  style={{ width: 30, height: 30, borderRadius: '50%', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center',
                    background: `linear-gradient(135deg, ${g.accent}, ${g.secondary})`,
                    border: active ? '2px solid #fff' : '2px solid transparent', boxShadow: active ? `0 0 0 2px ${g.accent}66` : 'none' }}
                >
                  {active && <Check size={13} color="#0a0a0a" />}
                </button>
              )
            })}
          </div>
        </PanelSection>

        <PanelSection label="Typography" hint={fontPreset ?? 'theme default'}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
            {[{ id: null, label: 'Theme', heading: 'inherit' as string }, ...FONT_PRESETS].map((p) => {
              const active = (p.id ?? null) === (fontPreset ?? null)
              return (
                <button
                  key={p.id ?? '__theme'}
                  onClick={() => setFontPreset(p.id)}
                  style={{
                    display: 'flex', flexDirection: 'column', gap: 2, padding: '10px 11px', borderRadius: 10, cursor: 'pointer', textAlign: 'left',
                    border: active ? EDIT_BORDER_ACTIVE : '1px solid #24272f',
                    background: active ? 'rgba(139,92,246,0.12)' : '#16181e',
                  }}
                >
                  <span style={{ fontSize: 20, lineHeight: 1, color: '#e8eaed', fontFamily: (p as any).heading === 'inherit' ? 'Inter, sans-serif' : (p as any).heading }}>Ag</span>
                  <span style={{ fontSize: 11, color: active ? '#c9bdf5' : '#aeb2ba' }}>{p.label}</span>
                </button>
              )
            })}
          </div>
        </PanelSection>

        <PanelSection label="Style mode" hint={styleMode ?? 'auto'}>
          <ModeSelector
            options={STYLE_OPTIONS}
            current={styleMode}
            onSelect={(id) => setStyleMode(id as typeof styleMode)}
            autoHint="follow cognition mode"
          />
        </PanelSection>

        <PanelSection label="Fine tuning">
          <Slider
            label="Cinematic intensity"
            value={cinematicBoost}
            min={-0.3}
            max={0.3}
            step={0.05}
            onChange={setCinematicBoost}
            format={(v) => (v > 0 ? `+${v.toFixed(2)}` : v.toFixed(2))}
          />
          <div style={{ height: 10 }} />
          <Toggle
            label="Chart storytelling"
            description="Peak / trend / focus overlays on charts"
            checked={storyOverlays}
            onChange={setStoryOverlays}
          />
        </PanelSection>
      </DesignPanel>
    </>
  )
}
