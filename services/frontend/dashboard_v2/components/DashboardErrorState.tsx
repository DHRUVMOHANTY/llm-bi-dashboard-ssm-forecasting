'use client'

// DS V3: the dashboard error state is now a thin wrapper over the shared ErrorState system
// (one component for every surface's failure). It only supplies the dashboard-specific 404
// copy + the GET hint; the shell, tokens, retry and 404 detection live in shared/ui/States.
import { ErrorState } from '@/shared/ui/States'

interface DashboardErrorStateProps {
  dashboardId: string
  error: Error
  onRetry: () => void
}

export function DashboardErrorState({ dashboardId, error, onRetry }: DashboardErrorStateProps) {
  const is404 = (error as { response?: { status?: number } }).response?.status === 404
  return (
    <ErrorState
      error={error}
      title={is404 ? 'Dashboard not found' : 'Failed to load dashboard'}
      description={is404
        ? `No dashboard with ID "${dashboardId}" is registered on the backend.`
        : undefined}
      onRetry={onRetry}
      hint={`GET /api/dashboard/${dashboardId}`}
    />
  )
}
