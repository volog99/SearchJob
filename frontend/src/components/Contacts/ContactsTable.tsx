import type { ColumnDef } from "@tanstack/react-table"
import type { ContactRow } from "@/client"
import {
  DataTable,
  type DataTableFeatures,
} from "@/components/Common/DataTable"
import EmptyState from "@/components/Common/EmptyState"
import { Badge } from "@/components/ui/badge"
import { formatDate } from "@/lib/dates"
import { deadlineText, isNetwork, NETWORK_LABEL } from "./contactRows"

const day = (value?: string | null) => (value ? formatDate(value) : "—")
const optional = { meta: { optional: true } }

/** Segni accanto al nome: «Non contattare» e «Rete LinkedIn» (contatto importato, di solito nascosto). */
export function Marks({ row }: { row: ContactRow }) {
  return (
    <>
      {row.status === "do_not_contact" && (
        <Badge variant="destructive" className="ml-2">
          Non contattare
        </Badge>
      )}
      {isNetwork(row) && (
        <Badge variant="outline" className="ml-2">
          {NETWORK_LABEL}
        </Badge>
      )}
    </>
  )
}

const columns: ColumnDef<DataTableFeatures, ContactRow>[] = [
  {
    id: "nome",
    header: "Nome",
    cell: ({ row: { original: r } }) => (
      <span className="font-medium">
        <button
          type="button"
          className="text-left hover:underline touch:py-2.5"
        >
          {r.title}
        </button>
        <Marks row={r} />
      </span>
    ),
  },
  {
    accessorKey: "role",
    header: "Ruolo",
    cell: (c) => c.getValue() ?? "—",
    ...optional,
  },
  {
    accessorKey: "company_name",
    header: "Azienda",
    cell: (c) => c.getValue() ?? "—",
    ...optional,
  },
  {
    accessorKey: "email",
    header: "Email",
    ...optional,
    cell: ({ row: { original: r } }) => (
      <>
        {r.email ?? "—"}
        {r.email_bounced && (
          <Badge variant="outline" className="ml-2">
            rimbalzata
          </Badge>
        )}
      </>
    ),
  },
  {
    accessorKey: "phone",
    header: "Telefono",
    cell: (c) => c.getValue() ?? "—",
    ...optional,
  },
  {
    accessorKey: "last_contact",
    header: "Ultimo contatto",
    cell: (c) => day(c.getValue() as string | null),
    ...optional,
  },
  {
    id: "scadenza",
    header: "Scadenza",
    accessorFn: (r) => deadlineText(r),
    ...optional,
  },
]

/** A due colonne l'elenco è stretto (prototipo): nome con ruolo, azienda, ultimo contatto, prossimo passo. */
const compactColumns: ColumnDef<DataTableFeatures, ContactRow>[] = [
  {
    id: "nome",
    header: "Nome",
    cell: ({ row: { original: r } }) => (
      <div className="min-w-0">
        <div className="truncate font-medium">
          {r.title}
          <Marks row={r} />
        </div>
        {r.role && (
          <div className="text-muted-foreground truncate text-xs">{r.role}</div>
        )}
      </div>
    ),
  },
  {
    accessorKey: "company_name",
    header: "Azienda",
    cell: (c) => (
      <span className="truncate">{(c.getValue() as string) ?? "—"}</span>
    ),
  },
  {
    accessorKey: "last_contact",
    header: "Ultimo contatto",
    cell: (c) => (
      <span className="font-mono text-sm">
        {day(c.getValue() as string | null)}
      </span>
    ),
  },
  {
    id: "prossimo",
    header: "Prossimo passo",
    accessorFn: (r) => deadlineText(r),
    cell: (c) => <span className="text-sm">{c.getValue() as string}</span>,
  },
]

/** Tabella della rubrica: un clic apre la scheda del contatto. Con `compact` sta accanto alla scheda (due colonne). */
export default function ContactsTable({
  rows,
  onOpen,
  query,
  compact,
  selectedId,
}: {
  rows: ContactRow[]
  onOpen: (id: string) => void
  compact?: boolean
  selectedId?: string
  /** Ricerca in corso: con zero righe si dice che la ricerca non ha trovato nulla (G32). */
  query?: string
}) {
  if (!rows.length && query?.trim())
    return (
      <EmptyState
        title={`Nessun risultato per «${query.trim()}».`}
        description="Prova con meno parole o con il nome dell'azienda."
      />
    )
  if (!rows.length)
    return (
      <div data-testid="contatti-vuoti">
        <EmptyState
          title="Nessun contatto."
          description="I contatti arrivano dagli annunci, dalle aziende e dalle risposte, oppure puoi aggiungerli a mano."
        />
      </div>
    )
  // sotto 1280 px un elenco a due righe: la tabella a 7 colonne non entra (G3, G4); un solo componente (G22)
  return (
    <DataTable
      columns={compact ? compactColumns : columns}
      data={rows}
      listBelow={compact ? 768 : 1280}
      isSelected={selectedId ? (r) => r.id === selectedId : undefined}
      pageSize={500} // la rubrica si scorre tutta, come prima: un contatto nuovo non finisce a pagina 2
      onRowClick={(r) => onOpen(r.id)}
    />
  )
}
