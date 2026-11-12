import type { ColumnDef } from "@tanstack/react-table"
import type { ContactRow } from "@/client"
import {
  DataTable,
  type DataTableFeatures,
} from "@/components/Common/DataTable"
import EmptyState from "@/components/Common/EmptyState"
import { Badge } from "@/components/ui/badge"
import { formatDate } from "@/lib/dates"
import { deadlineText } from "./contactRows"

const day = (value?: string | null) => (value ? formatDate(value) : "—")
const optional = { meta: { optional: true } }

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
        {r.status === "do_not_contact" && (
          <Badge variant="destructive" className="ml-2">
            Non contattare
          </Badge>
        )}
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

/** Tabella della rubrica: un clic apre la scheda del contatto. */
export default function ContactsTable({
  rows,
  onOpen,
  query,
}: {
  rows: ContactRow[]
  onOpen: (id: string) => void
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
      columns={columns}
      data={rows}
      listBelow={1280}
      pageSize={500} // la rubrica si scorre tutta, come prima: un contatto nuovo non finisce a pagina 2
      onRowClick={(r) => onOpen(r.id)}
    />
  )
}
