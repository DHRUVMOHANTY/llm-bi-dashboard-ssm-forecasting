import { useQuery } from '@tanstack/react-query'
import { forecastApi } from '@/shared/utilities/api'
import type { WidgetForecastResponse } from '@/shared/schema_types'

// Stable fingerprint so React Query doesn't retrain on every render.
// Uses input_length + sum as a fast hash — avoids serialising a large array.
function seriesKey(series: number[]): string {
  const sum = series.reduce((a, b) => a + b, 0)
  return `${series.length}:${Math.round(sum)}`
}

export const forecastKeys = {
  widget: (widgetId: string, seriesSig: string, horizon: number) =>
    ['forecast', 'widget', widgetId, seriesSig, horizon] as const,
}

interface UseForecastOptions {
  widgetId: string
  historical: number[]
  horizon: number
  targetColumn?: string
}

export function useForecast({
  widgetId,
  historical,
  horizon,
  targetColumn = 'value',
}: UseForecastOptions) {
  const sig = seriesKey(historical)

  return useQuery<WidgetForecastResponse, Error>({
    queryKey: forecastKeys.widget(widgetId, sig, horizon),
    queryFn: () =>
      forecastApi
        .run({ time_series: historical, horizon, target_column: targetColumn })
        .then((r) => r.data),
    enabled: historical.length >= 4 && horizon >= 1,
    staleTime: 15 * 60 * 1000,  // 15 min — Mamba is expensive, don't retrain on tab switch
    retry: 1,
    refetchOnWindowFocus: false,
  })
}
