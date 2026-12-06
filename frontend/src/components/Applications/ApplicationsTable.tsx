// Elenco delle candidature (grafica 2026-11-10 §6): DataTable con «Inviata il» in mono, canale con icona,
// stato come StatusBadge e «Conferma invio» per le bozze pronte; «Dettagli» apre il pannello laterale.
import { useMutation, useQueryClient } from "@tanstack/react-query"
import type { ColumnDef } from "@tanstack/react-table"
import { FileText, Mail, UserRound } from "lucide-react"

import { type ApplicationOut, ApplicationsService } from "@/client"
import {
  DataTable,
  type DataTableFeatures,
} from "@/components/Common/DataTable"
import StatusBadge from "@/components/Common/StatusBadge"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { formatDate } from "@/lib/dates"
import { K } from "@/lib/queryKeys"
import { outsideChannelLabel } from "./eventLog"
import { nextStep } from "./nextStep"

const CHANNEL: Record<string, [typeof Mail, string]> = {
  email: [Mail, "Posta"],
  form: [FileText, "Modulo"],
}

export default function ApplicationsTable({
  apps,
  profileId,
  onOpen,
  onPreview,
}: {
  apps: ApplicationOut[]
  profileId: string
  onOpen: (id: string) => void
  onPreview: (app: ApplicationOut) => void // «Rivedi e invia»: la finestra dell'anteprima
}) {
  const queryClient = useQueryClient()
  const confirm = useMutation({
    mutationFn: (appId: string) =>
      ApplicationsService.confirm({
        path: { application_id: appId },
        body: {},
      }),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.applications, profileId] }),
  })
  const columns: ColumnDef<DataTableFeatures, ApplicationOut>[] = [
    {
      accessorKey: "title",
      header: "Annuncio",
      cell: ({ row }) => (
        <span className="flex flex-col">
          <span className="flex items-center gap-2 font-medium">
            {row.original.title ?? "Annuncio"}
            {row.original.kind === "spontaneous" && (
              <Badge tone="ai" className="text-[11px]">
                Spontanea
              </Badge>
            )}
          </span>
          <span className="text-[13px] text-muted-foreground">
            {row.original.company ?? ""}
          </span>
        </span>
      ),
    },
    {
      accessorKey: "sent_at",
      header: "Inviata il",
      cell: ({ row }) => (
        <span className="font-mono text-[13px] whitespace-nowrap text-foreground-secondary tabular-nums">
          {row.original.sent_at ? formatDate(row.original.sent_at) : "—"}
        </span>
      ),
    },
    {
      accessorKey: "channel",
      header: "Canale",
      cell: ({ row }) => {
        const channel = row.original.channel ?? ""
        const [Icon, label] = row.original.self_reported
          ? [UserRound, outsideChannelLabel(channel)]
          : (CHANNEL[channel] ?? [Mail, channel || "—"])
        return (
          <span className="flex items-center gap-1.5 text-[13px]">
            <Icon className="size-4 text-muted-foreground" aria-hidden="true" />
            {label}
            {row.original.attachments.length > 0 && (
              <span className="text-muted-foreground">
                · {row.original.attachments.length} allegati
              </span>
            )}
          </span>
        )
      },
    },
    {
      accessorKey: "status",
      header: "Stato",
      cell: ({ row }) => (
        <span className="flex items-center gap-2">
          <StatusBadge
            status={row.original.status}
            selfReported={row.original.self_reported}
          />
          {row.original.status === "anteprima" && (
            <Button size="sm" onClick={() => onPreview(row.original)}>
              Rivedi e invia
            </Button>
          )}
          {row.original.status === "pronta" && (
            <Button
              size="sm"
              onClick={() => confirm.mutate(row.original.id)}
              disabled={confirm.isPending}
            >
              Conferma invio
            </Button>
          )}
        </span>
      ),
    },
    {
      id: "prossimo-passo",
      header: "Prossimo passo",
      cell: ({ row }) => (
        <span className="text-[13px] text-foreground-secondary">
          {nextStep(row.original)}
        </span>
      ),
    },
    {
      id: "actions",
      header: "",
      cell: ({ row }) => (
        <Button
          variant="outline"
          size="sm"
          aria-label={`Dettagli ${row.original.title ?? "annuncio"}`}
          onClick={() => onOpen(row.original.id)}
        >
          Dettagli
        </Button>
      ),
    },
  ]
  return (
    <div data-testid="vista-elenco">
      <DataTable columns={columns} data={apps} listBelow={1280} /> {/* G3 */}
    </div>
  )
}
