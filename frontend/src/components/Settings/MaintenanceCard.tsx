// Riquadro «Manutenzione» di Impostazioni → Sistema (spec otto funzioni §2.6): spazio usato, ultima manutenzione,
// controllo e compattazione, pulizia dei dati vecchi solo con conferma, ripristino dell'ultimo backup buono.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  type AppSettings,
  MaintenanceService,
  type MaintenanceStatus,
} from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import useRestoreGoodBackup from "@/components/Common/useRestoreGoodBackup"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDateTime } from "@/lib/dates"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import { SettingsGroup } from "./SettingsGroup"

export const mb = (bytes = 0) =>
  `${(bytes / 1_048_576).toFixed(1).replace(".", ",")} MB`

function Usage({ status }: { status: MaintenanceStatus }) {
  return (
    <dl
      className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm tabular-nums"
      data-testid="spazio-usato"
    >
      <dt className="text-muted-foreground">Database</dt>
      <dd>{mb(status.database_bytes)}</dd>
      <dt className="text-muted-foreground">File</dt>
      <dd>{mb(status.files_bytes)}</dd>
      <dt className="text-muted-foreground">Backup</dt>
      <dd>{mb(status.backup_bytes)}</dd>
      <dt className="text-muted-foreground">Ultima manutenzione</dt>
      <dd data-testid="ultima-manutenzione">
        {status.last_at ? formatDateTime(status.last_at) : "mai"}
        {status.last_at && status.ok && status.freed_bytes
          ? ` (liberati ${mb(status.freed_bytes)})`
          : ""}
      </dd>
    </dl>
  )
}

export function MaintenanceProblem({
  status,
  onRestore,
  pending,
}: {
  status: MaintenanceStatus
  onRestore: () => void
  pending: boolean
}) {
  if (status.restore_pending)
    return (
      <Alert variant="info">
        <AlertTitle>Ripristino pronto</AlertTitle>
        <AlertDescription>
          L'ultimo backup buono prende il posto del database al prossimo avvio
          di SearchJob.
        </AlertDescription>
      </Alert>
    )
  if (!status.problem && !status.error) return null
  return (
    <Alert variant={status.problem ? "destructive" : "warning"}>
      <AlertTitle>
        {status.problem
          ? "Il controllo ha trovato un problema nel database"
          : "Manutenzione non completata"}
      </AlertTitle>
      <AlertDescription className="flex flex-col items-start gap-2">
        <span className="break-words">{status.problem ?? status.error}</span>
        {status.problem && (
          <Button
            size="sm"
            variant="outline"
            pending={pending}
            disabled={pending}
            onClick={onRestore}
          >
            Ripristina l'ultimo backup buono
          </Button>
        )}
      </AlertDescription>
    </Alert>
  )
}

export default function MaintenanceCard({
  data,
  save,
}: {
  data?: AppSettings
  save: (body: Record<string, unknown>) => void
}) {
  const qc = useQueryClient()
  const confirm = useConfirm()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const q = useQuery({
    queryKey: [K.maintenance],
    queryFn: () => MaintenanceService.maintenanceStatus().then((r) => r.data),
  })
  const update = (next: MaintenanceStatus) =>
    qc.setQueryData([K.maintenance], next)
  const run = useMutation({
    mutationFn: () => MaintenanceService.runMaintenance().then((r) => r.data),
    onSuccess: (next) => {
      update(next)
      if (next.problem) showErrorToast("Il controllo ha trovato un problema")
      else if (next.error) showErrorToast(next.error)
      else showSuccessToast("Database controllato e compattato")
    },
    onError: (e) => showErrorToast(errorText(e)),
  })
  const clean = useMutation({
    mutationFn: async () => {
      const preview = (await MaintenanceService.cleanupPreview()).data
      if (!preview.jobs && !preview.files) {
        showSuccessToast(
          `Niente da pulire: nessun annuncio vecchio di ${preview.months} mesi né file orfano`,
        )
        return null
      }
      const ok = await confirm({
        title: "Pulire i dati vecchi?",
        description:
          `${preview.jobs} annunci scartati o scaduti da più di ${preview.months} mesi, senza candidatura, ` +
          `e ${preview.files} file non più usati: circa ${mb(preview.bytes)}. ` +
          "Se una fonte ripropone un annuncio scartato e cancellato, torna come nuovo. " +
          "Prima faccio un backup del database e dei file.",
        confirmLabel: "Pulisci",
        destructive: true,
      })
      if (!ok) return null
      return (
        await MaintenanceService.cleanupApply({
          body: { months: preview.months, confirm: true },
        })
      ).data
    },
    onSuccess: (done) => {
      if (!done) return
      showSuccessToast(
        `Puliti ${done.jobs} annunci e ${done.files} file (${mb(done.bytes)})`,
      )
      qc.invalidateQueries({ queryKey: [K.maintenance] })
    },
    onError: (e) => showErrorToast(errorText(e)),
  })
  const restore = useRestoreGoodBackup()
  const busy = run.isPending || clean.isPending
  return (
    <SettingsGroup
      section="sistema"
      group="Manutenzione"
      data={data}
      save={save}
      admin
    >
      {q.data ? (
        <>
          <Usage status={q.data} />
          <MaintenanceProblem
            status={q.data}
            onRestore={() => restore.mutate()}
            pending={restore.isPending}
          />
        </>
      ) : q.isError ? (
        <p className="text-sm text-muted-foreground">
          Non riesco a leggere lo stato della manutenzione.
        </p>
      ) : (
        <Skeleton className="h-24" />
      )}
      <p className="text-sm text-muted-foreground">
        Ogni mese, con l'app aperta, SearchJob fa un backup, controlla il
        database e lo compatta. Non cancella nulla da solo.
      </p>
      <div className="flex flex-wrap gap-2">
        <Button
          variant="outline"
          pending={run.isPending}
          disabled={busy}
          onClick={() => run.mutate()}
        >
          Controlla e compatta ora
        </Button>
        <Button
          variant="outline"
          pending={clean.isPending}
          disabled={busy}
          onClick={() => clean.mutate()}
        >
          Pulisci dati vecchi…
        </Button>
      </div>
    </SettingsGroup>
  )
}
