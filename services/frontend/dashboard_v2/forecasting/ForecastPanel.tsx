'use client'

import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Card, CardContent, CardHeader, CardTitle } from '@/shared/ui/Card'
import { Button } from '@/shared/ui/Button'
import { Badge } from '@/shared/ui/Badge'
import { forecastingApi } from '@/shared/utilities/api'
import type { Forecast, ForecastRequest } from '@/shared/schema_types'

interface ForecastPanelProps {
  datasetId: string
  forecastCandidates: string[]
  dateColumn: string | null
}

export function ForecastPanel({
  datasetId,
  forecastCandidates,
  dateColumn,
}: ForecastPanelProps) {
  const [targetColumn, setTargetColumn] = useState(forecastCandidates[0] ?? '')
  const [horizon, setHorizon] = useState(12)
  const [result, setResult] = useState<Forecast | null>(null)

  const { mutate, isPending } = useMutation({
    mutationFn: (body: ForecastRequest) => forecastingApi.create(body).then((r) => r.data),
    onSuccess: (data) => setResult(data),
  })

  const run = () => {
    if (!targetColumn) return
    mutate({ dataset_id: datasetId, target_column: targetColumn, date_column: dateColumn ?? undefined, horizon, model_type: 'mamba' })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm flex items-center gap-2">
          Mamba SSM Forecast
          <Badge variant="default">CUDA</Badge>
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <div className="flex gap-2 flex-wrap">
          <select
            className="flex-1 h-8 rounded-md border border-border bg-input px-2 text-sm text-foreground"
            value={targetColumn}
            onChange={(e) => setTargetColumn(e.target.value)}
          >
            {forecastCandidates.map((col) => (
              <option key={col} value={col}>{col}</option>
            ))}
          </select>
          <select
            className="w-24 h-8 rounded-md border border-border bg-input px-2 text-sm text-foreground"
            value={horizon}
            onChange={(e) => setHorizon(Number(e.target.value))}
          >
            {[6, 12, 24, 36].map((h) => (
              <option key={h} value={h}>{h} steps</option>
            ))}
          </select>
          <Button size="sm" onClick={run} disabled={isPending || !targetColumn}>
            {isPending ? 'Running…' : 'Run Forecast'}
          </Button>
        </div>

        {result?.status === 'complete' && result.result && (
          <div className="text-xs text-muted-foreground">
            <span className="text-foreground font-medium">
              {result.result.forecast.length}-step forecast
            </span>{' '}
            · train_loss {result.result.train_loss.toExponential(1)}
            · {result.result.mamba_available ? 'Mamba SSM' : 'Statistical fallback'}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
