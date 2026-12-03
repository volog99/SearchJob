// Aggiornamento con un clic (spec otto funzioni §2.7): versione nuova con i titoli dei commit e «Aggiorna».
// Il server esce con il codice 4, avvia.ps1 aggiorna e riavvia: la pagina si ricarica quando risponde di nuovo.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useState } from "react"

import { type UpdateStatus, UpdatesService, UtilsService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { LoadingButton } from "@/components/ui/loading-button"
import { Skeleton } from "@/components/ui/skeleton"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDateTime } from "@/lib/dates"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"

const RELOAD_POLL_MS = 3000

/** Dopo «Aggiorna»: si aspetta che il server si spenga e torni, poi si ricarica la pagina. */
function useReloadWhenBack(waiting: boolean) {
  useEffect(() => {
    if (!waiting) return
    let wentDown = false
    const id = window.setInterval(() => {
      UtilsService.healthCheck()
        .then(() => {
          if (wentDown) window.location.reload()
        })
        .catch(() => {
          wentDown = true
        })
    }, RELOAD_POLL_MS)
    return () => window.clearInterval(id)
  }, [waiting])
}

export function UpdateDetails({
  status,
  admin,
  onCheck,
  onApply,
  checking,
  applying,
}: {
  status: UpdateStatus
  admin: boolean
  onCheck: () => void
  onApply: () => void
  checking: boolean
  applying: boolean
}) {
  if (!status.enabled)
    return <p className="text-sm text-muted-foreground">{status.problem}</p>
  if (status.updating)
    return (
      <p className="text-sm" role="status">
        SearchJob si sta aggiornando e riparte da solo: la pagina si ricarica
        quando è pronto.
      </p>
    )
  const commits = status.commits ?? []
  const behind = status.behind ?? 0
  const more = behind - commits.length
  return (
    <div className="flex flex-col gap-3 text-sm">
      {status.available ? (
        <>
          <p className="font-medium">
            C'è una versione nuova di SearchJob ({behind}{" "}
            {behind === 1 ? "modifica" : "modifiche"}):
          </p>
          <ul className="list-disc pl-5" data-testid="novita-aggiornamento">
            {commits.map((title, i) => (
              // i titoli possono ripetersi: la posizione nell'elenco è stabile
              <li key={i}>{title}</li>
            ))}
            {more > 0 ? <li>e altre {more}</li> : null}
          </ul>
        </>
      ) : status.checked_at ? (
        <p>SearchJob è aggiornato.</p>
      ) : (
        <p className="text-muted-foreground">Controllo in corso…</p>
      )}
      {status.problem ? <p className="text-warning">{status.problem}</p> : null}
      <p className="text-muted-foreground tabular-nums">
        Ultimo controllo:{" "}
        {status.checked_at ? formatDateTime(status.checked_at) : "n.d."}
        {" · si controlla da solo ogni 6 ore"}
      </p>
      {admin ? (
        <div className="flex flex-wrap gap-2">
          {status.available ? (
            <LoadingButton
              loading={applying}
              disabled={!status.can_update}
              onClick={onApply}
            >
              Aggiorna
            </LoadingButton>
          ) : null}
          <LoadingButton variant="outline" loading={checking} onClick={onCheck}>
            Controlla ora
          </LoadingButton>
        </div>
      ) : null}
    </div>
  )
}

export default function UpdateCard({ admin }: { admin: boolean }) {
  const qc = useQueryClient()
  const confirm = useConfirm()
  const { showErrorToast } = useCustomToast()
  const [waiting, setWaiting] = useState(false)
  useReloadWhenBack(waiting)
  const q = useQuery({
    queryKey: [K.updates],
    queryFn: () => UpdatesService.readUpdateStatus().then((r) => r.data),
    meta: { errorToast: false },
  })
  const save = (data: UpdateStatus) => qc.setQueryData([K.updates], data)
  const check = useMutation({
    mutationFn: () => UpdatesService.checkUpdates().then((r) => r.data),
    onSuccess: save,
    onError: (e) => showErrorToast(errorText(e)),
  })
  const apply = useMutation({
    mutationFn: () => UpdatesService.applyUpdate().then((r) => r.data),
    onSuccess: (data) => {
      save(data)
      setWaiting(true)
    },
    onError: (e) => showErrorToast(errorText(e)),
  })
  const onApply = async () => {
    const ok = await confirm({
      title: "Aggiornare SearchJob adesso?",
      description:
        "SearchJob si chiude, salva una copia dei dati, scarica la versione nuova e riparte: può volerci qualche minuto. Se un passo non riesce (anche la compilazione dell'interfaccia) l'aggiornamento si annulla e SearchJob torna da solo alla versione di prima.",
      confirmLabel: "Aggiorna",
    })
    if (ok) apply.mutate()
  }
  return (
    <Card data-testid="aggiornamenti">
      <CardHeader>
        <CardTitle>Aggiornamenti</CardTitle>
      </CardHeader>
      <CardContent>
        {q.data ? (
          <UpdateDetails
            status={q.data}
            admin={admin}
            onCheck={() => check.mutate()}
            onApply={onApply}
            checking={check.isPending}
            applying={apply.isPending}
          />
        ) : q.isError ? (
          <p className="text-sm text-muted-foreground">
            Non riesco a leggere lo stato degli aggiornamenti.
          </p>
        ) : (
          <Skeleton className="h-16" />
        )}
      </CardContent>
    </Card>
  )
}
