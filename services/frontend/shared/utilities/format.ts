import { format, formatDistanceToNow, parseISO } from 'date-fns'

export function formatNumber(value: number, decimals = 2): string {
  if (Math.abs(value) >= 1_000_000_000_000)
    return `${(value / 1_000_000_000_000).toFixed(1)}T`
  if (Math.abs(value) >= 1_000_000_000)
    return `${(value / 1_000_000_000).toFixed(1)}B`
  if (Math.abs(value) >= 1_000_000)
    return `${(value / 1_000_000).toFixed(1)}M`
  if (Math.abs(value) >= 1_000)
    return `${(value / 1_000).toFixed(1)}K`
  return value.toFixed(decimals)
}

export function formatCurrency(value: number, symbol = '$'): string {
  return `${symbol}${formatNumber(value)}`
}

export function formatPercent(value: number, decimals = 1): string {
  return `${value.toFixed(decimals)}%`
}

export function formatDate(iso: string, fmt = 'MMM d, yyyy'): string {
  return format(parseISO(iso), fmt)
}

export function formatRelativeTime(iso: string): string {
  return formatDistanceToNow(parseISO(iso), { addSuffix: true })
}
