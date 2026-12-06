// Registro degli invii al cloud (F55): chi li ha ricevuti, cosa, se c'era un'immagine, quanti dati sostituiti. Mai il testo.
import { useQuery } from "@tanstack/react-query"

import { AiService } from "@/client"
import QueryState from "@/components/Common/QueryState"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { formatDateTime } from "@/lib/dates"
import { K } from "@/lib/queryKeys"

export type CloudCall = {
  at: string
  destination: string
  what: string
  subject: string
  pii_count: number
  ok: boolean
}

export function CloudLogView({ rows }: { rows: CloudCall[] }) {
  return (
    <Table data-testid="registro-cloud">
      <TableHeader>
        <TableRow>
          <TableHead>Quando</TableHead>
          <TableHead>A chi</TableHead>
          <TableHead>Cosa</TableHead>
          <TableHead>Contenuto</TableHead>
          <TableHead className="text-right">Dati sostituiti</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((r) => (
          <TableRow key={`${r.at}-${r.destination}-${r.what}`}>
            <TableCell className="text-muted-foreground whitespace-nowrap">
              {formatDateTime(r.at)}
            </TableCell>
            <TableCell>{r.destination}</TableCell>
            <TableCell>
              {r.what}
              {!r.ok && (
                <span className="text-muted-foreground"> · non riuscito</span>
              )}
            </TableCell>
            <TableCell>{r.subject}</TableCell>
            <TableCell className="text-right tabular-nums">
              {r.pii_count}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

export default function CloudLog() {
  const q = useQuery({
    queryKey: [K.appSettings, "cloud-log"],
    queryFn: () => AiService.cloudLog().then((r) => r.data as CloudCall[]),
  })
  return (
    <div className="flex flex-col gap-2">
      <p className="text-sm text-muted-foreground">
        Ogni volta che un testo parte verso un'AI nel cloud resta qui una riga:
        a chi, per cosa, se c'era un'immagine e quanti nomi e contatti sono
        stati sostituiti da segnaposto. Il testo inviato non si salva. Restano
        fuori le chiamate di sistema senza un profilo (per esempio i controlli
        di una chiave).
      </p>
      <QueryState
        what="il registro degli invii"
        loading={q.isLoading}
        error={q.error}
        onRetry={() => q.refetch()}
        empty={(q.data ?? []).length === 0}
        emptyTitle="Nessun invio al cloud"
        emptyDescription="Finora niente è uscito dal PC: con i modelli sul tuo computer non parte nulla."
      >
        <CloudLogView rows={q.data ?? []} />
      </QueryState>
    </div>
  )
}
