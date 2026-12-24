'use client'

import { useState, useEffect, useCallback, useRef, useMemo } from 'react'
import {
  ChevronLeft, ChevronRight, Maximize2, Minimize2,
  MessageSquare, X, Download, Loader2, FileText, Image,
  Pencil, RotateCcw, GripVertical, Undo2, Redo2,
} from 'lucide-react'
import { SlideCanvas } from '@/presentation_engine_v2/slides/SlideCanvas'
import { getSlideTheme } from '@/presentation_engine_v2/themes'
import { resolveDesignSystem, defaultStyleForTheme } from '@/presentation_engine_v2/design_system'
import { PresentationDesignButton } from '@/presentation_engine_v2/design_editor/PresentationDesignButton'
import { usePresentationControls } from '@/presentation_engine_v2/design_editor/controlsStore'
import { applyAccentGrade } from '@/presentation_engine_v2/design_editor/colorGrades'
import { useEditorStore } from '@/presentation_engine_v2/surface_editor/editorStore'
import { resolveEffectiveDeck, baseInstances } from '@/presentation_engine_v2/surface_editor/resolveEffectiveDeck'
import { SlideInspector } from '@/presentation_engine_v2/surface_editor/SlideInspector'
import { SlideThumbnail } from '@/presentation_engine_v2/surface_editor/SlideThumbnail'
import { ADD_OPTIONS, makeSlide } from '@/presentation_engine_v2/surface_editor/slideTemplates'
import { buildImagePptx, buildPdf, captureVisibleSlide } from '@/presentation_engine_v2/export'
import type { PresentationSchema, VisualIntent } from '@/shared/schema_types/presentation'
import { GovernanceNotice } from '@/shared/governance/GovernanceNotice'

type ExportFormat = 'pptx' | 'pdf'

interface PresentationRendererProps {
  schema: PresentationSchema
  onExit?: () => void
  /** Deep-link / restore: the 0-based slide to open on (clamped to range). */
  initialSlide?: number
  /** URL-driven theme preview (?theme=<id>) — takes precedence over the deck's stored theme. */
  themeOverride?: string
}

const delay = (ms: number) => new Promise<void>(resolve => setTimeout(resolve, ms))

export function PresentationRenderer({ schema, onExit, initialSlide = 0, themeOverride: themeOverrideProp }: PresentationRendererProps) {
  const [currentIndex, setCurrentIndex] = useState(Math.max(0, initialSlide))
  const [direction, setDirection] = useState<1 | -1>(1)
  const [isFullscreen, setIsFullscreen] = useState(false)
  const [showNotes, setShowNotes] = useState(false)
  const [showVisualIntent, setShowVisualIntent] = useState(false)
  const [showExportMenu, setShowExportMenu] = useState(false)
  // null = idle; { format, captured, total } = exporting
  const [exportState, setExportState] = useState<{
    format: ExportFormat
    captured: number
    total: number
  } | null>(null)
  const containerRef = useRef<HTMLDivElement>(null)
  const exportMenuRef = useRef<HTMLDivElement>(null)

  // Live theme + style-mode overrides from the design editor; fall back to generated.
  const themeOverride = usePresentationControls((s) => s.themeOverride)
  const styleMode = usePresentationControls((s) => s.styleMode)
  const cinematicBoost = usePresentationControls((s) => s.cinematicBoost)
  const fontPreset = usePresentationControls((s) => s.fontPreset)
  const accentGrade = usePresentationControls((s) => s.accentGrade)
  // Theme + live accent grade — the grade re-colors accent/gradient/glow/chart lead.
  const baseTheme = getSlideTheme(themeOverrideProp ?? themeOverride ?? schema.theme?.themeId)
  const theme = useMemo(() => applyAccentGrade(baseTheme, accentGrade), [baseTheme, accentGrade])
  // Phase 46D — a theme OWNS composition: when the user hasn't explicitly chosen a style register,
  // the theme's own register drives type scale / spacing / motion / chrome. So "Boardroom" composes
  // differently from "Executive Dark", not just recolours. An explicit user style still wins.
  const effectiveStyle = styleMode ?? defaultStyleForTheme(theme.id)
  // Resolve the design system once per deck — cognition mode + archetype + style mode
  // reshape typography, spacing, radius, motion and cinematic intensity. Cached/memoized.
  const ds = useMemo(
    () => resolveDesignSystem({ theme, mode: schema.verbosity, archetype: schema.archetype, styleMode: effectiveStyle, cinematicBoost, fontPreset }),
    [theme, schema.verbosity, schema.archetype, effectiveStyle, cinematicBoost, fontPreset],
  )

  // ── Surface editor: compose generated deck + overrides → effective deck ──
  const deckId = schema.presentationId
  const editMode = useEditorStore((s) => s.editMode)
  const setEditMode = useEditorStore((s) => s.setEditMode)
  const deckEdits = useEditorStore((s) => s.decks[deckId])
  const resetDeck = useEditorStore((s) => s.resetDeck)
  const reorder = useEditorStore((s) => s.reorder)
  const duplicateSlide = useEditorStore((s) => s.duplicate)
  const addSlide = useEditorStore((s) => s.addSlide)
  const [showAddMenu, setShowAddMenu] = useState(false)
  const undo = useEditorStore((s) => s.undo)
  const redo = useEditorStore((s) => s.redo)
  const canUndo = useEditorStore((s) => s.past.length > 0)
  const canRedo = useEditorStore((s) => s.future.length > 0)
  const [dragId, setDragId] = useState<string | null>(null)
  const [dragOver, setDragOver] = useState<number | null>(null)
  const effective = useMemo(() => resolveEffectiveDeck(schema, deckEdits), [schema, deckEdits])
  const instances = deckEdits?.order ?? baseInstances(schema)

  const slides = effective.slides
  const total = slides.length
  const safeIndex = Math.min(currentIndex, Math.max(0, total - 1))
  // Keep the index valid when edits change the slide count.
  useEffect(() => { setCurrentIndex((i) => Math.min(i, Math.max(0, total - 1))) }, [total])
  const current = slides[safeIndex]
  const notes = (current as { speakerNotes?: string }).speakerNotes
  const isExporting = exportState !== null

  const go = useCallback(
    (dir: 1 | -1) => {
      const next = currentIndex + dir
      if (next < 0 || next >= total) return
      setDirection(dir)
      setCurrentIndex(next)
    },
    [currentIndex, total]
  )

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (isExporting || showExportMenu) return
      if (e.key === 'ArrowRight' || e.key === ' ') { e.preventDefault(); go(1) }
      if (e.key === 'ArrowLeft')                    { e.preventDefault(); go(-1) }
      if (e.key === 'f' || e.key === 'F')           toggleFullscreen()
      if (e.key === 'Escape' && isFullscreen)       exitFullscreen()
      if (e.key === 'n' || e.key === 'N')           setShowNotes(v => !v)
      if (e.key === 'v' || e.key === 'V')           setShowVisualIntent(v => !v)
      // Editor shortcuts (don't hijack typing in inputs)
      const typing = ['INPUT', 'TEXTAREA', 'SELECT'].includes((e.target as HTMLElement)?.tagName)
      if (editMode && !typing && (e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'z') {
        e.preventDefault()
        if (e.shiftKey) redo(); else undo()
      }
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [go, isFullscreen, isExporting, showExportMenu, editMode])

  // Close export menu on outside click
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (showExportMenu && !exportMenuRef.current?.contains(e.target as Node)) {
        setShowExportMenu(false)
      }
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [showExportMenu])

  const toggleFullscreen = useCallback(async () => {
    const el = containerRef.current
    if (!el) return
    if (!document.fullscreenElement) {
      await el.requestFullscreen().catch(() => {})
      setIsFullscreen(true)
    } else {
      await document.exitFullscreen().catch(() => {})
      setIsFullscreen(false)
    }
  }, [])

  const exitFullscreen = useCallback(async () => {
    if (document.fullscreenElement) await document.exitFullscreen().catch(() => {})
    setIsFullscreen(false)
  }, [])

  useEffect(() => {
    const handler = () => setIsFullscreen(!!document.fullscreenElement)
    document.addEventListener('fullscreenchange', handler)
    return () => document.removeEventListener('fullscreenchange', handler)
  }, [])

  // ── Core export pipeline ─────────────────────────────────────────────────────
  // Navigates through each slide while it's VISIBLE on screen, captures the
  // native 1280×720 div with html2canvas, then assembles PPTX or PDF.
  const runExport = async (format: ExportFormat) => {
    setShowExportMenu(false)
    const savedIndex = currentIndex
    const savedDir = direction
    setExportState({ format, captured: 0, total })

    try {
      const images: string[] = []

      for (let i = 0; i < slides.length; i++) {
        // Navigate to slide i
        setDirection(1)
        setCurrentIndex(i)
        setExportState({ format, captured: i, total })

        // AnimatePresence transition: 350ms
        // ECharts async render: up to 500ms
        // html2canvas rAF cycles in captureVisibleSlide: ~32ms
        // Buffer for slow machines: 300ms
        await delay(1200)

        const img = await captureVisibleSlide()
        images.push(img)
        setExportState({ format, captured: i + 1, total })
      }

      // Build the file
      if (format === 'pptx') {
        await buildImagePptx(schema, images)
      } else {
        await buildPdf(schema, images)
      }
    } catch (err) {
      console.error('Export error:', err)
      alert(`Export failed: ${err instanceof Error ? err.message : String(err)}`)
    } finally {
      // Restore navigation state
      setDirection(savedDir)
      setCurrentIndex(savedIndex)
      setExportState(null)
    }
  }

  const progressPct = total > 1 ? (currentIndex / (total - 1)) * 100 : 100
  const exportPct = exportState
    ? (exportState.captured / exportState.total) * 100
    : 0

  return (
    <div
      ref={containerRef}
      className="flex flex-col w-full h-full"
      style={{ backgroundColor: '#090909', userSelect: 'none' }}
    >
      {/* Governance gate — quarantine banner when the package failed the consistency gate. */}
      <GovernanceNotice schema={schema as unknown as { quarantined?: boolean }} className="shrink-0 m-2" />
      {/* Top control bar */}
      <div
        className="flex items-center justify-between shrink-0"
        style={{ height: 48, paddingLeft: 16, paddingRight: 16, backgroundColor: '#111', borderBottom: '1px solid #222' }}
      >
        {/* Left: exit + title */}
        <div className="flex items-center" style={{ gap: 12 }}>
          {onExit && (
            <button
              onClick={onExit}
              className="flex items-center justify-center rounded-lg transition-colors hover:bg-white/10"
              style={{ width: 30, height: 30, color: '#888' }}
              title="Exit"
            >
              <X size={14} />
            </button>
          )}
          <span style={{ fontFamily: 'Inter, system-ui, sans-serif', fontSize: 12, color: '#666', maxWidth: 280, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {schema.title}
          </span>
        </div>

        {/* Center: prev / counter / next */}
        <div className="flex items-center" style={{ gap: 6 }}>
          <button
            onClick={() => go(-1)}
            disabled={currentIndex === 0 || isExporting}
            style={{ width: 30, height: 30, display: 'flex', alignItems: 'center', justifyContent: 'center', color: currentIndex === 0 || isExporting ? '#444' : '#aaa', cursor: currentIndex === 0 || isExporting ? 'not-allowed' : 'pointer', background: 'none', border: 'none' }}
          >
            <ChevronLeft size={16} />
          </button>
          <span style={{ fontFamily: 'Inter, system-ui, sans-serif', fontSize: 12, color: '#aaa', minWidth: 56, textAlign: 'center' }}>
            {currentIndex + 1} / {total}
          </span>
          <button
            onClick={() => go(1)}
            disabled={currentIndex === total - 1 || isExporting}
            style={{ width: 30, height: 30, display: 'flex', alignItems: 'center', justifyContent: 'center', color: currentIndex === total - 1 || isExporting ? '#444' : '#aaa', cursor: currentIndex === total - 1 || isExporting ? 'not-allowed' : 'pointer', background: 'none', border: 'none' }}
          >
            <ChevronRight size={16} />
          </button>
        </div>

        {/* Right: edit + design + export + notes + fullscreen */}
        <div className="flex items-center" style={{ gap: 4 }}>

          {/* Edit mode toggle */}
          <button
            onClick={() => setEditMode(!editMode)}
            title={editMode ? 'Done editing' : 'Edit deck'}
            style={{
              display: 'flex', alignItems: 'center', gap: 5, height: 30, padding: '0 9px', borderRadius: 8,
              background: editMode ? 'rgba(139,92,246,0.16)' : 'none', border: editMode ? '1px solid rgba(139,92,246,0.4)' : 'none',
              color: editMode ? '#a78bfa' : '#888', cursor: 'pointer', fontSize: 12,
            }}
          >
            <Pencil size={13} />{editMode ? 'Editing' : 'Edit'}
          </button>
          {editMode && (
            <>
              <button onClick={() => undo()} disabled={!canUndo} title="Undo (⌘Z)"
                style={{ width: 30, height: 30, display: 'flex', alignItems: 'center', justifyContent: 'center', borderRadius: 8, background: 'none', border: 'none', color: canUndo ? '#aaa' : '#444', cursor: canUndo ? 'pointer' : 'default' }}>
                <Undo2 size={14} />
              </button>
              <button onClick={() => redo()} disabled={!canRedo} title="Redo (⌘⇧Z)"
                style={{ width: 30, height: 30, display: 'flex', alignItems: 'center', justifyContent: 'center', borderRadius: 8, background: 'none', border: 'none', color: canRedo ? '#aaa' : '#444', cursor: canRedo ? 'pointer' : 'default' }}>
                <Redo2 size={14} />
              </button>
              {deckEdits && (
                <button onClick={() => resetDeck(deckId)} title="Discard all edits"
                  style={{ display: 'flex', alignItems: 'center', gap: 5, height: 30, padding: '0 9px', borderRadius: 8, background: 'none', border: 'none', color: '#888', cursor: 'pointer', fontSize: 12 }}>
                  <RotateCcw size={12} />Reset
                </button>
              )}
            </>
          )}

          {/* Design system — live theme switching */}
          <PresentationDesignButton generatedThemeId={schema.theme?.themeId} />

          {/* Export button + dropdown */}
          <div ref={exportMenuRef} style={{ position: 'relative' }}>
            <button
              onClick={() => { if (!isExporting) setShowExportMenu(v => !v) }}
              disabled={isExporting}
              title={isExporting ? `Exporting ${exportState?.captured}/${total}…` : 'Export'}
              style={{
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                height: 30, paddingLeft: 8, paddingRight: 8, minWidth: 30,
                gap: 5, borderRadius: 8, background: 'none', border: 'none',
                color: isExporting ? theme.accent : '#888',
                cursor: isExporting ? 'wait' : 'pointer',
              }}
            >
              {isExporting
                ? <><Loader2 size={12} className="animate-spin" /><span style={{ fontFamily: 'Inter, system-ui, sans-serif', fontSize: 11, color: theme.accent }}>{exportState?.captured}/{total}</span></>
                : <Download size={14} />
              }
            </button>

            {/* Format dropdown */}
            {showExportMenu && !isExporting && (
              <div
                style={{
                  position: 'absolute', top: 36, right: 0,
                  backgroundColor: '#1a1a1a',
                  border: '1px solid #333',
                  borderRadius: 10,
                  overflow: 'hidden',
                  minWidth: 160,
                  boxShadow: '0 8px 24px rgba(0,0,0,0.6)',
                  zIndex: 100,
                }}
              >
                <div style={{ padding: '6px 12px 4px', fontFamily: 'Inter, system-ui, sans-serif', fontSize: 10, color: '#555', textTransform: 'uppercase', letterSpacing: '0.08em' }}>
                  Export as
                </div>
                {([
                  { format: 'pptx' as ExportFormat, label: 'PowerPoint (.pptx)', Icon: Download },
                  { format: 'pdf'  as ExportFormat, label: 'PDF (.pdf)', Icon: FileText },
                ] as const).map(({ format, label, Icon }) => (
                  <button
                    key={format}
                    onClick={() => runExport(format)}
                    style={{
                      display: 'flex', alignItems: 'center', gap: 10,
                      width: '100%', padding: '9px 14px',
                      fontFamily: 'Inter, system-ui, sans-serif',
                      fontSize: 13, color: '#ccc',
                      background: 'none', border: 'none', cursor: 'pointer',
                      textAlign: 'left',
                    }}
                    onMouseEnter={e => (e.currentTarget.style.backgroundColor = '#2a2a2a')}
                    onMouseLeave={e => (e.currentTarget.style.backgroundColor = 'transparent')}
                  >
                    <Icon size={13} style={{ color: theme.accent, flexShrink: 0 }} />
                    {label}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Speaker notes */}
          {notes && (
            <button
              onClick={() => setShowNotes(v => !v)}
              title="Toggle speaker notes (N)"
              style={{
                width: 30, height: 30, display: 'flex', alignItems: 'center', justifyContent: 'center',
                borderRadius: 8, background: 'none', border: 'none',
                color: showNotes ? theme.accent : '#888',
                backgroundColor: showNotes ? `${theme.accent}18` : 'transparent',
                cursor: 'pointer',
              }}
            >
              <MessageSquare size={14} />
            </button>
          )}

          {/* Fullscreen */}
          <button
            onClick={toggleFullscreen}
            title="Fullscreen (F)"
            className="flex items-center justify-center rounded-lg transition-colors hover:bg-white/10"
            style={{ width: 30, height: 30, color: '#888', background: 'none', border: 'none', cursor: 'pointer' }}
          >
            {isFullscreen ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
          </button>
        </div>
      </div>

      {/* Progress bar — export fills from slides captured; normal shows navigation position */}
      <div style={{ height: 2, backgroundColor: '#1a1a1a', flexShrink: 0 }}>
        <div
          style={{
            height: '100%',
            width: `${isExporting ? exportPct : progressPct}%`,
            background: isExporting ? `linear-gradient(90deg, ${theme.accent}, ${theme.accentSecondary})` : theme.accentGradient,
            transition: 'width 0.4s ease',
          }}
        />
      </div>

      {/* Slide canvas */}
      <div className="flex-1 min-h-0" style={{ position: 'relative' }}>
        <SlideCanvas
          slide={current}
          slideIndex={safeIndex}
          direction={direction}
          theme={theme}
          ds={ds}
          totalSlides={total}
        />

        {/* Slide inspector — guided structural + semantic edits for the current slide */}
        {editMode && !isExporting && current && (
          <SlideInspector
            deckId={deckId}
            instances={instances}
            slide={current}
            index={safeIndex}
            total={total}
            onIndexChange={setCurrentIndex}
            onClose={() => setEditMode(false)}
          />
        )}

        {/* Live thumbnail filmstrip — overview, jump nav + drag-to-reorder while editing */}
        {editMode && !isExporting && (
          <div
            onMouseDown={(e) => e.stopPropagation()}
            style={{ position: 'absolute', left: 14, right: 330, bottom: 14, zIndex: 40, display: 'flex', alignItems: 'center', gap: 8, padding: 8, borderRadius: 12, background: 'rgba(13,15,20,0.94)', border: '1px solid #262932', backdropFilter: 'blur(6px)' }}
          >
            {/* Scrollable thumbnails — overflow kept INSIDE here so the add-menu (which
                opens upward) is never clipped by the rail's overflow. */}
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, overflowX: 'auto', flex: 1, minWidth: 0 }}>
            {slides.map((sl, i) => {
              const edited = Boolean(deckEdits?.patches[sl.id])
              return (
                <div
                  key={sl.id}
                  draggable
                  onDragStart={() => setDragId(sl.id)}
                  onDragOver={(e) => { e.preventDefault(); if (dragOver !== i) setDragOver(i) }}
                  onDrop={(e) => {
                    e.preventDefault()
                    if (dragId) { reorder(deckId, instances, dragId, i); setCurrentIndex(i) }
                    setDragId(null); setDragOver(null)
                  }}
                  onDragEnd={() => { setDragId(null); setDragOver(null) }}
                  onClick={() => setCurrentIndex(i)}
                  title={`${i + 1}. ${sl.type} — drag to reorder`}
                  style={{
                    position: 'relative', flexShrink: 0, cursor: 'grab', borderRadius: 8, padding: 2,
                    border: dragOver === i ? '2px solid #c9bdf5' : i === safeIndex ? '2px solid #8b5cf6' : '2px solid transparent',
                    background: i === safeIndex ? 'rgba(139,92,246,0.16)' : 'transparent',
                    opacity: dragId === sl.id ? 0.4 : 1,
                    transition: 'border-color 0.1s, opacity 0.1s',
                  }}
                >
                  <SlideThumbnail slide={sl} theme={theme} ds={ds} width={120} />
                  <span style={{ position: 'absolute', top: 4, left: 4, fontSize: 9, fontWeight: 700, color: '#fff', background: 'rgba(0,0,0,0.6)', borderRadius: 4, padding: '1px 5px', lineHeight: 1.4 }}>{i + 1}</span>
                  {edited && <span title="edited" style={{ position: 'absolute', top: 4, right: 4, width: 7, height: 7, borderRadius: '50%', background: '#a78bfa', boxShadow: '0 0 0 2px rgba(13,15,20,0.9)' }} />}
                </div>
              )
            })}
            </div>
            {/* Add slide — type picker (new block) + duplicate current. Outside the
                scroll container so its upward popover isn't clipped. */}
            <div style={{ position: 'relative', flexShrink: 0 }}>
              <button
                onClick={() => setShowAddMenu((v) => !v)}
                title="Add slide"
                style={{ width: 40, height: 68, borderRadius: 8, cursor: 'pointer', border: '1px dashed #3a3d46', background: showAddMenu ? 'rgba(139,92,246,0.14)' : 'transparent', color: showAddMenu ? '#a78bfa' : '#8b919b', fontSize: 20, lineHeight: 1, display: 'flex', alignItems: 'center', justifyContent: 'center' }}
              >
                +
              </button>
              {showAddMenu && (
                <div style={{ position: 'absolute', bottom: 76, left: 0, width: 176, padding: 6, borderRadius: 12, background: 'rgba(16,18,24,0.98)', border: '1px solid #2c2f38', boxShadow: '0 16px 40px rgba(0,0,0,0.55)', display: 'flex', flexDirection: 'column', gap: 2 }}>
                  <div style={{ fontSize: 9, color: '#6b7280', textTransform: 'uppercase', letterSpacing: '0.08em', padding: '4px 8px 2px' }}>Add slide</div>
                  {ADD_OPTIONS.map((o) => (
                    <button
                      key={o.type}
                      onClick={() => { addSlide(deckId, instances, current.id, makeSlide(o.type, 'x')); setShowAddMenu(false); setCurrentIndex(safeIndex + 1) }}
                      style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: 1, padding: '7px 9px', borderRadius: 8, background: 'transparent', border: 'none', cursor: 'pointer', textAlign: 'left' }}
                      onMouseEnter={(e) => (e.currentTarget.style.background = '#1d2028')}
                      onMouseLeave={(e) => (e.currentTarget.style.background = 'transparent')}
                    >
                      <span style={{ fontSize: 12.5, fontWeight: 600, color: '#e8eaed' }}>{o.label}</span>
                      <span style={{ fontSize: 10, color: '#7c828c' }}>{o.hint}</span>
                    </button>
                  ))}
                  <div style={{ height: 1, background: '#23262e', margin: '4px 0' }} />
                  <button
                    onClick={() => { duplicateSlide(deckId, instances, current.id); setShowAddMenu(false); setCurrentIndex(safeIndex + 1) }}
                    style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: 1, padding: '7px 9px', borderRadius: 8, background: 'transparent', border: 'none', cursor: 'pointer', textAlign: 'left' }}
                    onMouseEnter={(e) => (e.currentTarget.style.background = '#1d2028')}
                    onMouseLeave={(e) => (e.currentTarget.style.background = 'transparent')}
                  >
                    <span style={{ fontSize: 12.5, fontWeight: 600, color: '#e8eaed' }}>Duplicate current</span>
                    <span style={{ fontSize: 10, color: '#7c828c' }}>Copy this slide (keeps data)</span>
                  </button>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Export overlay — slides cycle underneath; user sees progress */}
        {isExporting && (
          <div
            className="absolute inset-0 flex flex-col items-center justify-center"
            style={{ backgroundColor: 'rgba(0,0,0,0.72)', zIndex: 20, backdropFilter: 'blur(3px)' }}
          >
            <Loader2 size={30} className="animate-spin" style={{ color: theme.accent, marginBottom: 14 }} />
            <p style={{ fontFamily: 'Inter, system-ui, sans-serif', fontSize: 14, color: '#ddd', marginBottom: 4 }}>
              Capturing slide {exportState?.captured ?? 0} of {total}
            </p>
            <p style={{ fontFamily: 'Inter, system-ui, sans-serif', fontSize: 11, color: '#555' }}>
              {exportState?.format === 'pdf' ? 'PDF' : 'PowerPoint'} · 2× resolution · ~{Math.ceil(total * 1.5)}s total
            </p>
          </div>
        )}

        {/* Click zones — disabled while editing so slide interactions don't navigate */}
        {!isExporting && !editMode && (
          <>
            <div className="absolute left-0 top-0 bottom-0" style={{ width: 80, cursor: currentIndex > 0 ? 'pointer' : 'default', zIndex: 10 }} onClick={() => go(-1)} />
            <div className="absolute right-0 top-0 bottom-0" style={{ width: 80, cursor: currentIndex < total - 1 ? 'pointer' : 'default', zIndex: 10 }} onClick={() => go(1)} />
          </>
        )}

        {/* Visual-intent inspector (toggle: V) — shows the per-slide visual cognition */}
        {showVisualIntent && !isExporting && current.visualIntent && (
          <VisualIntentBadge intent={current.visualIntent} accent={theme.accent} />
        )}
      </div>

      {/* Speaker notes */}
      {showNotes && notes && (
        <div style={{ flexShrink: 0, maxHeight: 120, backgroundColor: '#111', borderTop: '1px solid #222', padding: '12px 24px', overflow: 'auto' }}>
          <span style={{ fontFamily: 'Inter, system-ui, sans-serif', fontSize: 10, fontWeight: 600, color: '#555', textTransform: 'uppercase', letterSpacing: '0.1em', display: 'block', marginBottom: 6 }}>
            Speaker Notes
          </span>
          <p style={{ fontFamily: 'Inter, system-ui, sans-serif', fontSize: 13, lineHeight: 1.65, color: '#aaa' }}>
            {notes}
          </p>
        </div>
      )}

      {/* Keyboard hint */}
      <div style={{ flexShrink: 0, height: 24, backgroundColor: '#0a0a0a', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 20 }}>
        {[['←→', 'navigate'], ['F', 'fullscreen'], ['N', 'notes'], ['V', 'visual intent']].map(([key, label]) => (
          <span key={key} style={{ fontFamily: 'Inter, system-ui, sans-serif', fontSize: 10, color: '#333' }}>
            <span style={{ color: '#555', marginRight: 4 }}>{key}</span>{label}
          </span>
        ))}
      </div>
    </div>
  )
}

// Visual-intent inspector — surfaces the per-slide visual cognition the backend stamped.
const _MOOD_DOT: Record<string, string> = {
  optimistic: '#22c55e', urgent: '#ef4444', cautious: '#f59e0b',
  curious: '#a855f7', balanced: '#0ea5e9', calm: '#64748b', neutral: '#94a3b8',
}

function VisualIntentBadge({ intent, accent }: { intent: VisualIntent; accent: string }) {
  const rows: [string, string][] = [
    ['pacing', intent.pacingRole],
    ['hierarchy', intent.hierarchy],
    ['layout', intent.layoutStyle],
    ['attention', intent.attentionFlow],
    ['mood', intent.mood],
  ]
  const Bar = ({ label, value }: { label: string; value: number }) => (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <span style={{ width: 70, color: '#888' }}>{label}</span>
      <div style={{ flex: 1, height: 5, borderRadius: 3, background: '#222', overflow: 'hidden' }}>
        <div style={{ width: `${Math.round(value * 100)}%`, height: '100%', background: accent }} />
      </div>
      <span style={{ width: 30, textAlign: 'right', color: '#bbb' }}>{value.toFixed(2)}</span>
    </div>
  )
  return (
    <div
      style={{
        position: 'absolute', left: 16, bottom: 16, zIndex: 30,
        width: 248, padding: '12px 14px',
        backgroundColor: 'rgba(10,10,12,0.92)', backdropFilter: 'blur(6px)',
        border: '1px solid #2a2a2a', borderRadius: 12,
        fontFamily: 'ui-monospace, SFMono-Regular, monospace', fontSize: 11,
        boxShadow: '0 12px 32px rgba(0,0,0,0.5)',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 10 }}>
        <span style={{ width: 7, height: 7, borderRadius: '50%', background: _MOOD_DOT[intent.mood] ?? accent }} />
        <span style={{ color: '#ddd', fontWeight: 600, letterSpacing: '0.04em' }}>VISUAL INTENT</span>
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginBottom: 10 }}>
        <Bar label="weight" value={intent.visualWeight} />
        <Bar label="cinematic" value={intent.cinematicLevel} />
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        {rows.map(([k, v]) => (
          <div key={k} style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span style={{ color: '#888' }}>{k}</span>
            <span style={{ color: '#ddd' }}>{v}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
