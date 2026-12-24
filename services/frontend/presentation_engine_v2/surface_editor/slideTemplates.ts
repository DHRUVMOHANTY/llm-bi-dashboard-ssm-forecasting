// ── Surface Editor · New-slide templates ──────────────────────────────────────────
//
// Editable starting points for user-inserted slides. Text-first blocks (narrative /
// section / stat / summary) — data-backed blocks (chart / KPI / forecast) are added by
// duplicating an existing data slide, since they need a computed dataset.

import type { SlideSchema } from '@/shared/schema_types/presentation'

export type AddableType = 'narrative' | 'section' | 'stat' | 'summary'

export interface AddOption {
  type: AddableType
  label: string
  hint: string
}

export const ADD_OPTIONS: AddOption[] = [
  { type: 'section', label: 'Section', hint: 'Divider headline' },
  { type: 'narrative', label: 'Narrative', hint: 'Story paragraph' },
  { type: 'stat', label: 'Stat', hint: 'One big number' },
  { type: 'summary', label: 'Summary', hint: 'Bulleted takeaways' },
]

export function makeSlide(type: AddableType, id: string): SlideSchema {
  switch (type) {
    case 'section':
      return { id, type: 'narrative', title: 'New Section', text: 'A short framing line for this section.' } as SlideSchema
    case 'narrative':
      return { id, type: 'narrative', title: 'Narrative', text: 'Add your narrative here — what the data is telling us.' } as SlideSchema
    case 'stat':
      return { id, type: 'stat', title: 'Headline Metric', label: 'Metric', value: '0', trend: 'neutral', context: 'What this number means.' } as SlideSchema
    case 'summary':
      return { id, type: 'summary', title: 'Summary', points: ['First takeaway', 'Second takeaway', 'Third takeaway'], conclusion: 'The bottom line.' } as SlideSchema
  }
}
