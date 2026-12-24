// AI storytelling flow types — used by transformer orchestration in Phase 9
export interface StoryBeat {
  order: number
  title: string
  narrative: string
  chartType?: string
  kpis?: string[]
}

export interface StoryFlow {
  id: string
  title: string
  audience: 'executive' | 'analyst' | 'investor'
  beats: StoryBeat[]
}
