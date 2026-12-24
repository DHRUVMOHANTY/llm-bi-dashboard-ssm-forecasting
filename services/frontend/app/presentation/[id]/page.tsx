'use client'

import { useQuery } from '@tanstack/react-query'
import { PresentationRenderer } from '@/presentation_engine_v2/renderer/PresentationRenderer'
import { presentationsApi } from '@/shared/utilities/api'
import { AlertCircle, Loader2 } from 'lucide-react'
import Link from 'next/link'

export default function PresentationViewPage({
  params,
  searchParams,
}: {
  params: { id: string }
  searchParams?: { slide?: string; theme?: string }
}) {
  // Deep-link to a specific slide (?slide=N, 1-based) — shareable per-slide links.
  const slideParam = Number(searchParams?.slide)
  const initialSlide = Number.isFinite(slideParam) && slideParam > 0 ? slideParam - 1 : 0
  // Preview a deck in a specific theme (?theme=<id>) — overrides the deck's stored theme.
  const themeOverride = searchParams?.theme
  const { data: schema, isLoading, isError, error } = useQuery({
    queryKey: ['presentation', params.id],
    queryFn: () => presentationsApi.get(params.id).then(r => r.data),
    staleTime: 10 * 60 * 1000,
    retry: (count, err) => {
      if ((err as { response?: { status?: number } }).response?.status === 404) return false
      return count < 2
    },
  })

  if (isLoading) {
    return (
      <div className="w-full h-screen bg-black flex items-center justify-center gap-3">
        <Loader2 size={20} className="text-white/40 animate-spin" />
        <span className="text-white/40 text-sm">Loading presentation…</span>
      </div>
    )
  }

  if (isError || !schema) {
    return (
      <div className="w-full h-screen bg-black flex flex-col items-center justify-center gap-3 text-center px-4">
        <AlertCircle size={20} className="text-red-400" />
        <p className="text-white/60 text-sm">
          {(error as Error)?.message ?? 'Presentation not found'}
        </p>
        <Link href="/presentations" className="text-xs text-blue-400 hover:underline mt-1">
          ← Back to presentations
        </Link>
      </div>
    )
  }

  return (
    <div className="w-full h-screen">
      {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
      <PresentationRenderer schema={schema as any} initialSlide={initialSlide} themeOverride={themeOverride} />
    </div>
  )
}
