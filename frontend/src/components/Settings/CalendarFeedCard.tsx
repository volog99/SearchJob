// Calendario in abbonamento (spec funzioni prima del collaudo §2.6, scelta 4a): un indirizzo per profilo, servito
// da questo PC. Il token in chiaro arriva solo alla creazione: dopo si può solo rigenerare o spegnere.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { CalendarService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import QueryState from "@/components/Common/QueryState"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import useActiveProfile from "@/hooks/useActiveProfile"
import { useCopyToClipboard } from "@/hooks/useCopyToClipboard"
import { runDownload, saveBlob } from "@/lib/download"
import { errorText } from "@/lib/errorText"
import { profileKey, refetchAfterWrite } from "@/lib/queryKeys"

export function CalendarFeed({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const confirm = useConfirm()
  const [copied, copy] = useCopyToClipboard()
  const [address, setAddress] = useState<string | null>(null)
  const key = profileKey(profileId, "calendar-feed")
  const status = useQuery({
    queryKey: key,
    queryFn: () =>
      CalendarService.feedStatus({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const create = useMutation({
    mutationFn: () =>
      CalendarService.feedCreate({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    onSuccess: (data) => {
      setAddress(data.path ? `${window.location.origin}${data.path}` : null)
      void refetchAfterWrite(queryClient, key)
    },
  })
  const off = useMutation({
    mutationFn: () =>
      CalendarService.feedOff({ path: { profile_id: profileId } }),
    onSuccess: () => {
      setAddress(null)
      void refetchAfterWrite(queryClient, key)
    },
  })
  const download = () =>
    runDownload(`calendar:${profileId}`, async () => {
      const res = await CalendarService.feedDownload({
        path: { profile_id: profileId },
        responseType: "blob",
      })
      saveBlob(res.data, "SearchJob_calendario.ics")
    })
  const regenerate = async () => {
    const ok = await confirm({
      title: "Rigenerare l'indirizzo del calendario?",
      description:
        "Il vecchio indirizzo smette di funzionare: dovrai incollare quello nuovo nel calendario.",
      confirmLabel: "Rigenera",
    })
    if (ok) create.mutate()
  }
  const turnOff = async () => {
    const ok = await confirm({
      title: "Spegnere il calendario in abbonamento?",
      description:
        "L'indirizzo smette di funzionare e il calendario non si aggiorna più.",
      confirmLabel: "Spegni",
    })
    if (ok) off.mutate()
  }
  const busy = create.isPending || off.isPending
  const failed = create.error ?? off.error
  return (
    <div className="flex flex-col gap-3 text-sm">
      <p className="text-muted-foreground">
        Colloqui, scadenze degli annunci salvati e solleciti in un calendario
        che si aggiorna da solo. Funziona con le app sul PC: Outlook classico
        («Aggiungi calendario» › «Da Internet») e Thunderbird.
      </p>
      <p className="text-warning">
        Il nuovo Outlook, Google Calendar e il telefono non arrivano a questo
        computer, e l'indirizzo uscirebbe dal PC: per loro usa «Scarica tutto in
        .ics».
      </p>
      <QueryState
        what="lo stato del calendario"
        loading={status.isLoading}
        error={status.error}
        onRetry={() => void status.refetch()}
        rows={1}
      >
        <div className="flex flex-col gap-2">
          {address && (
            <div className="flex flex-col gap-1">
              <div className="flex items-center gap-2">
                <Input
                  readOnly
                  value={address}
                  aria-label="Indirizzo del calendario"
                  aria-describedby="calendar-feed-once"
                  onFocus={(e) => e.currentTarget.select()}
                />
                <Button variant="outline" onClick={() => copy(address)}>
                  {copied === address ? "Copiato" : "Copia"}
                </Button>
              </div>
              <span
                id="calendar-feed-once"
                className="text-xs text-muted-foreground"
              >
                Copialo ora: per sicurezza non si vede di nuovo. Se lo perdi,
                rigeneralo. Chi lo ha vede i tuoi impegni: non condividerlo.
              </span>
            </div>
          )}
          <div className="flex flex-wrap items-center gap-2">
            {status.data?.active ? (
              <>
                <Button variant="outline" disabled={busy} onClick={regenerate}>
                  Rigenera l'indirizzo
                </Button>
                <Button variant="outline" disabled={busy} onClick={turnOff}>
                  Spegni
                </Button>
              </>
            ) : (
              <Button disabled={busy} onClick={() => create.mutate()}>
                Crea l'indirizzo
              </Button>
            )}
            <Button variant="outline" onClick={download}>
              Scarica tutto in .ics
            </Button>
          </div>
          {failed && <p className="text-destructive">{errorText(failed)}</p>}
        </div>
      </QueryState>
    </div>
  )
}

export default function CalendarFeedCard() {
  const id = useActiveProfile().active?.id
  if (!id)
    return (
      <p className="text-sm text-muted-foreground">
        Crea un profilo per avere il calendario dei tuoi impegni.
      </p>
    )
  return <CalendarFeed key={id} profileId={id} />
}
