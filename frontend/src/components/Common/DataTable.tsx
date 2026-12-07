// Tabella dati (spec 2026-11-10 §3): intestazioni 12 px maiuscole, righe 44 px; sotto md diventa un elenco a due righe.
import {
  type ColumnDef,
  createPaginatedRowModel,
  flexRender,
  type RowData,
  rowPaginationFeature,
  tableFeatures,
  useTable,
} from "@tanstack/react-table"
import {
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
} from "lucide-react"
import { Fragment, type ReactNode } from "react"

import { Button } from "@/components/ui/button"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { useWidthBelow } from "@/hooks/useMobile"
import { cn } from "@/lib/utils"

declare module "@tanstack/react-table" {
  interface ColumnMeta<TFeatures, TData, TValue> {
    /** Nell'elenco compatto la cella si nasconde quando è vuota. */
    optional?: boolean
  }
}

const dataTableFeatures = tableFeatures({
  rowPaginationFeature,
  paginatedRowModel: createPaginatedRowModel(),
})

export type DataTableFeatures = typeof dataTableFeatures

interface DataTableProps<TData extends RowData> {
  columns: ColumnDef<DataTableFeatures, TData>[]
  data: TData[]
  /** Identità della riga (di serie la posizione): serve se `below` ha uno stato. */
  rowId?: (row: TData) => string
  /** Sotto questa larghezza della finestra la tabella diventa un elenco a due righe (G3, G4). */
  listBelow?: number
  /** Righe per pagina (di serie 10); un elenco da scorrere tutto (rubrica) ne passa di più. */
  pageSize?: number
  /** Clic sulla riga (tabella ed elenco): apre il dettaglio. */
  onRowClick?: (row: TData) => void
  /** Riga scelta (elenco con dettaglio affiancato): evidenziata e segnata per i lettori di schermo. */
  isSelected?: (row: TData) => boolean
  /** Contenuto aperto sotto la riga (modifica o conferma in riga); `null` = niente. */
  below?: (row: TData) => ReactNode
}

/** Celle vuote fuori dall'elenco compatto: niente file di «—». */
const filled = (v: unknown) =>
  v !== null && v !== undefined && v !== "" && v !== "—"

const EMPTY = "Nessuna riga."

export function DataTable<TData extends RowData>({
  columns,
  data,
  rowId,
  listBelow = 768,
  pageSize,
  onRowClick,
  isSelected,
  below,
}: DataTableProps<TData>) {
  const table = useTable({
    ...(pageSize
      ? { initialState: { pagination: { pageIndex: 0, pageSize } } }
      : {}),
    features: dataTableFeatures,
    data,
    columns,
    ...(rowId ? { getRowId: rowId } : {}),
  })
  const mobile = useWidthBelow(listBelow)
  const rows = table.getRowModel().rows

  return (
    <div className="flex flex-col gap-4">
      {mobile ? (
        <ul className="divide-row-divider divide-y" data-slot="data-list">
          {rows.length ? (
            rows.map((row) => {
              const [first, ...rest] = row.getAllCells()
              return (
                <li
                  key={row.id}
                  className={cn(
                    "flex flex-col gap-0.5 py-3",
                    onRowClick && "cursor-pointer",
                  )}
                  onClick={onRowClick && (() => onRowClick(row.original))}
                  onKeyDown={
                    onRowClick &&
                    ((e) => e.key === "Enter" && onRowClick(row.original))
                  }
                >
                  <div className="text-sm font-medium">
                    {flexRender(
                      first.column.columnDef.cell,
                      first.getContext(),
                    )}
                  </div>
                  <div className="text-muted-foreground flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px]">
                    {rest
                      .filter(
                        (cell) =>
                          !cell.column.columnDef.meta?.optional ||
                          filled(cell.getValue()),
                      )
                      .map((cell) => (
                        <span key={cell.id}>
                          {flexRender(
                            cell.column.columnDef.cell,
                            cell.getContext(),
                          )}
                        </span>
                      ))}
                  </div>
                  {below?.(row.original)}
                </li>
              )
            })
          ) : (
            <li className="text-muted-foreground py-8 text-center text-sm">
              {EMPTY}
            </li>
          )}
        </ul>
      ) : (
        <Table>
          <TableHeader className="bg-surface-2">
            {table.getHeaderGroups().map((headerGroup) => (
              <TableRow key={headerGroup.id} className="hover:bg-transparent">
                {headerGroup.headers.map((header) => (
                  <TableHead key={header.id}>
                    {header.isPlaceholder
                      ? null
                      : flexRender(
                          header.column.columnDef.header,
                          header.getContext(),
                        )}
                  </TableHead>
                ))}
              </TableRow>
            ))}
          </TableHeader>
          <TableBody>
            {rows.length ? (
              rows.map((row) => {
                const open = below?.(row.original)
                return (
                  <Fragment key={row.id}>
                    <TableRow
                      className={cn(onRowClick && "cursor-pointer")}
                      data-state={
                        isSelected?.(row.original) ? "selected" : undefined
                      }
                      aria-current={
                        isSelected?.(row.original) ? "true" : undefined
                      }
                      onClick={onRowClick && (() => onRowClick(row.original))}
                    >
                      {row.getAllCells().map((cell) => (
                        <TableCell key={cell.id}>
                          {flexRender(
                            cell.column.columnDef.cell,
                            cell.getContext(),
                          )}
                        </TableCell>
                      ))}
                    </TableRow>
                    {open && (
                      <TableRow className="hover:bg-transparent">
                        <TableCell colSpan={columns.length} className="p-0">
                          {open}
                        </TableCell>
                      </TableRow>
                    )}
                  </Fragment>
                )
              })
            ) : (
              <TableRow className="hover:bg-transparent">
                <TableCell
                  colSpan={columns.length}
                  className="text-muted-foreground h-32 text-center"
                >
                  {EMPTY}
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      )}

      {table.getPageCount() > 1 && (
        <div className="flex flex-col items-start justify-between gap-4 border-t p-4 sm:flex-row sm:items-center">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
            <div className="text-muted-foreground text-sm">
              Righe{" "}
              {table.state.pagination.pageIndex *
                table.state.pagination.pageSize +
                1}
              –
              {Math.min(
                (table.state.pagination.pageIndex + 1) *
                  table.state.pagination.pageSize,
                data.length,
              )}{" "}
              di{" "}
              <span className="text-foreground font-medium">{data.length}</span>
            </div>
            <div className="flex items-center gap-x-2">
              <p className="text-muted-foreground text-sm">Righe per pagina</p>
              <Select
                value={`${table.state.pagination.pageSize}`}
                onValueChange={(value) => {
                  table.setPageSize(Number(value))
                }}
              >
                <SelectTrigger size="sm" className="w-[70px]">
                  <SelectValue placeholder={table.state.pagination.pageSize} />
                </SelectTrigger>
                <SelectContent side="top">
                  {[5, 10, 25, 50].map((pageSize) => (
                    <SelectItem key={pageSize} value={`${pageSize}`}>
                      {pageSize}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="flex items-center gap-x-6">
            <div className="text-muted-foreground flex items-center gap-x-1 text-sm">
              <span>Pagina</span>
              <span className="text-foreground font-medium">
                {table.state.pagination.pageIndex + 1}
              </span>
              <span>di</span>
              <span className="text-foreground font-medium">
                {table.getPageCount()}
              </span>
            </div>

            <div className="flex items-center gap-x-1">
              <Button
                variant="outline"
                size="icon-sm"
                aria-label="Prima pagina"
                onClick={() => table.setPageIndex(0)}
                disabled={!table.getCanPreviousPage()}
              >
                <ChevronsLeft />
              </Button>
              <Button
                variant="outline"
                size="icon-sm"
                aria-label="Pagina precedente"
                onClick={() => table.previousPage()}
                disabled={!table.getCanPreviousPage()}
              >
                <ChevronLeft />
              </Button>
              <Button
                variant="outline"
                size="icon-sm"
                aria-label="Pagina successiva"
                onClick={() => table.nextPage()}
                disabled={!table.getCanNextPage()}
              >
                <ChevronRight />
              </Button>
              <Button
                variant="outline"
                size="icon-sm"
                aria-label="Ultima pagina"
                onClick={() => table.setPageIndex(table.getPageCount() - 1)}
                disabled={!table.getCanNextPage()}
              >
                <ChevronsRight />
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
