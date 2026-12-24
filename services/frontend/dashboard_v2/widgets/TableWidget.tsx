'use client'

import React, { useMemo, useState } from 'react'
import {
  useReactTable,
  getCoreRowModel,
  getSortedRowModel,
  getPaginationRowModel,
  flexRender,
  type ColumnDef,
  type SortingState,
} from '@tanstack/react-table'
import { ChevronUp, ChevronDown, ChevronsUpDown, ChevronLeft, ChevronRight } from 'lucide-react'
import { cn } from '@/shared/utilities/cn'
import { Button } from '@/shared/ui'
import { WidgetWrapper } from './WidgetWrapper'
import type { TableWidgetSchema } from '@/shared/schema_types/dashboard'

interface TableWidgetProps {
  schema: TableWidgetSchema
  animationIndex?: number
}

export const TableWidget = React.memo(function TableWidget({ schema, animationIndex }: TableWidgetProps) {
  const [sorting, setSorting] = useState<SortingState>([])
  const rows = schema.computedData?.rows ?? []
  const pageSize = schema.pageSize ?? 10

  // Aurora data-tier: numeric columns are right-aligned + tabular-mono so figures align in
  // columns (decimals line up). Detected from the data, not assumed.
  const numericCols = useMemo(() => {
    const set = new Set<string>()
    for (const col of schema.columns) {
      const sample = rows.find((r) => r[col] !== null && r[col] !== undefined)?.[col]
      if (typeof sample === 'number') set.add(col)
    }
    return set
  }, [schema.columns, rows])

  const columns = useMemo<ColumnDef<Record<string, unknown>>[]>(
    () =>
      schema.columns.map((col) => ({
        id: col,
        accessorKey: col,
        header: col,
        cell: ({ getValue }) => {
          const v = getValue()
          if (v === null || v === undefined) return <span className="text-muted-foreground">—</span>
          return String(v)
        },
      })),
    [schema.columns]
  )

  const table = useReactTable({
    data: rows,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: schema.sortable ? getSortedRowModel() : getCoreRowModel(),
    getPaginationRowModel: schema.pagination ? getPaginationRowModel() : getCoreRowModel(),
    initialState: { pagination: { pageSize } },
  })

  const headerRight = (
    <span className="text-xs text-muted-foreground tabular-nums">
      {rows.length} rows
    </span>
  )

  return (
    <WidgetWrapper
      title={schema.title}
      animationIndex={animationIndex}
      headerRight={headerRight}
      noPadding
    >
      <div className="flex flex-col h-full">
        <div className="flex-1 overflow-auto">
          <table className="w-full text-xs">
            <thead className="sticky top-0 z-10 bg-card border-b border-border/50">
              {table.getHeaderGroups().map((hg) => (
                <tr key={hg.id}>
                  {hg.headers.map((header) => (
                    <th
                      key={header.id}
                      className={cn(
                        'px-3 py-2 font-medium text-muted-foreground whitespace-nowrap select-none',
                        numericCols.has(header.column.id) ? 'text-right' : 'text-left',
                        schema.sortable && header.column.getCanSort() && 'cursor-pointer hover:text-foreground'
                      )}
                      onClick={schema.sortable ? header.column.getToggleSortingHandler() : undefined}
                    >
                      <div className={cn('flex items-center gap-1', numericCols.has(header.column.id) && 'justify-end')}>
                        {flexRender(header.column.columnDef.header, header.getContext())}
                        {schema.sortable && (
                          <SortIcon sorted={header.column.getIsSorted()} />
                        )}
                      </div>
                    </th>
                  ))}
                </tr>
              ))}
            </thead>
            <tbody>
              {table.getRowModel().rows.length === 0 ? (
                <tr>
                  <td colSpan={schema.columns.length} className="px-3 py-8 text-center text-muted-foreground">
                    No data
                  </td>
                </tr>
              ) : (
                table.getRowModel().rows.map((row) => (
                  <tr
                    key={row.id}
                    className="border-b border-border/30 transition-colors hover:bg-muted/30"
                  >
                    {row.getVisibleCells().map((cell) => (
                      <td
                        key={cell.id}
                        className={cn(
                          'px-3 py-2 text-foreground/90 whitespace-nowrap',
                          numericCols.has(cell.column.id) && 'text-right tabular-nums'
                        )}
                        style={numericCols.has(cell.column.id) ? { fontFamily: 'var(--font-mono)' } : undefined}
                      >
                        {flexRender(cell.column.columnDef.cell, cell.getContext())}
                      </td>
                    ))}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {schema.pagination && table.getPageCount() > 1 && (
          <div className="flex items-center justify-between px-3 py-2 border-t border-border/50 shrink-0">
            <span className="text-xs text-muted-foreground">
              Page {table.getState().pagination.pageIndex + 1} of {table.getPageCount()}
            </span>
            <div className="flex gap-1">
              <Button
                variant="ghost" size="icon"
                onClick={() => table.previousPage()}
                disabled={!table.getCanPreviousPage()}
                className="h-6 w-6"
              >
                <ChevronLeft className="w-3 h-3" />
              </Button>
              <Button
                variant="ghost" size="icon"
                onClick={() => table.nextPage()}
                disabled={!table.getCanNextPage()}
                className="h-6 w-6"
              >
                <ChevronRight className="w-3 h-3" />
              </Button>
            </div>
          </div>
        )}
      </div>
    </WidgetWrapper>
  )
})

function SortIcon({ sorted }: { sorted: false | 'asc' | 'desc' }) {
  if (sorted === 'asc') return <ChevronUp className="w-3 h-3 text-primary" />
  if (sorted === 'desc') return <ChevronDown className="w-3 h-3 text-primary" />
  return <ChevronsUpDown className="w-3 h-3 opacity-30" />
}
