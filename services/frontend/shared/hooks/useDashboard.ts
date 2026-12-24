import { useQuery } from '@tanstack/react-query'
import { dashboardApi } from '@/shared/utilities/api'
import type { DashboardMeta, DashboardSchema } from '@/shared/schema_types/dashboard'

// ── Query keys ───────────────────────────────────────────────────────────────
// Exported so other modules can do queryClient.invalidateQueries({ queryKey: dashboardKeys.all })

export const dashboardKeys = {
  all:    () => ['dashboards'] as const,
  detail: (id: string) => ['dashboard', id] as const,
}

// ── useDashboards ─────────────────────────────────────────────────────────────

export function useDashboards() {
  return useQuery<DashboardMeta[], Error>({
    queryKey: dashboardKeys.all(),
    queryFn: () => dashboardApi.list().then(r => r.data),
    staleTime: 10 * 60 * 1000, // 10 min — dashboard list rarely changes
    refetchOnWindowFocus: false,
  })
}

// ── useDashboard ──────────────────────────────────────────────────────────────

export function useDashboard(id: string) {
  return useQuery<DashboardSchema, Error>({
    queryKey: dashboardKeys.detail(id),
    queryFn: () => dashboardApi.get(id).then(r => r.data),
    staleTime: 5 * 60 * 1000,  // 5 min — schema won't change between tab switches
    refetchOnWindowFocus: false,
    retry: (failureCount, error) => {
      // Don't retry 404s — the dashboard doesn't exist
      if ((error as { response?: { status?: number } }).response?.status === 404) return false
      return failureCount < 2
    },
    enabled: !!id,
  })
}
