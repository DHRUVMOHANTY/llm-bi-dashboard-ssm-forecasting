import { create } from 'zustand'
import type { DashboardSchema, FilterSchema } from '@/shared/schema_types/dashboard'

interface FilterState {
  [column: string]: unknown
}

interface DashboardState {
  activeDashboardId: string | null
  schema: DashboardSchema | null
  filters: FilterState
  setActiveDashboard: (id: string | null) => void
  setSchema: (schema: DashboardSchema | null) => void
  setFilter: (column: string, value: unknown) => void
  applyFilterSchema: (filters: FilterSchema[]) => void
  clearFilters: () => void
}

export const useDashboardStore = create<DashboardState>((set) => ({
  activeDashboardId: null,
  schema: null,
  filters: {},
  setActiveDashboard: (id) => set({ activeDashboardId: id }),
  setSchema: (schema) => set({ schema, activeDashboardId: schema?.dashboardId ?? null }),
  setFilter: (column, value) =>
    set((state) => ({ filters: { ...state.filters, [column]: value } })),
  applyFilterSchema: (filterSchemas) =>
    set(() => ({
      filters: Object.fromEntries(filterSchemas.map((f) => [f.field, f.value ?? null])),
    })),
  clearFilters: () => set({ filters: {} }),
}))
