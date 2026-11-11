import type { ContactRow } from "@/client"
import EmptyState from "@/components/Common/EmptyState"
import { Badge } from "@/components/ui/badge"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { formatDate } from "@/lib/dates"
import { deadlineText } from "./contactRows"

const day = (value?: string | null) => (value ? formatDate(value) : "—")

/** Tabella della rubrica: un clic apre la scheda del contatto. */
export default function ContactsTable({
  rows,
  onOpen,
}: {
  rows: ContactRow[]
  onOpen: (id: string) => void
}) {
  if (!rows.length)
    return (
      <div data-testid="contatti-vuoti">
        <EmptyState
          title="Nessun contatto."
          description="I contatti arrivano dagli annunci, dalle aziende e dalle risposte, oppure puoi aggiungerli a mano."
        />
      </div>
    )
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Nome</TableHead>
          <TableHead>Ruolo</TableHead>
          <TableHead>Azienda</TableHead>
          <TableHead>Email</TableHead>
          <TableHead>Telefono</TableHead>
          <TableHead>Ultimo contatto</TableHead>
          <TableHead>Scadenza</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((r) => (
          <TableRow
            key={r.id}
            className="cursor-pointer"
            onClick={() => onOpen(r.id)}
          >
            <TableCell className="min-w-40 whitespace-normal font-medium">
              <button
                type="button"
                className="text-left hover:underline touch:py-2.5"
                onClick={() => onOpen(r.id)}
              >
                {r.title}
              </button>
              {r.status === "do_not_contact" && (
                <Badge variant="destructive" className="ml-2">
                  Non contattare
                </Badge>
              )}
            </TableCell>
            <TableCell>{r.role ?? "—"}</TableCell>
            <TableCell>{r.company_name ?? "—"}</TableCell>
            <TableCell>
              {r.email ?? "—"}
              {r.email_bounced && (
                <Badge variant="outline" className="ml-2">
                  rimbalzata
                </Badge>
              )}
            </TableCell>
            <TableCell>{r.phone ?? "—"}</TableCell>
            <TableCell>{day(r.last_contact)}</TableCell>
            <TableCell>{deadlineText(r)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
