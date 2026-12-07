// Sotto la riga di una fonte imparata: stato dell'apprendimento, accesso, CAPTCHA e i pulsanti che servono.
import { useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { type LearnOut, SourcesService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import ForgetSession from "./ForgetSession"
import { accessLine, rowSummary } from "./learnState"

export default function LearnRowInfo({
  learn,
  name,
  onOpen,
}: {
  learn: LearnOut
  name: string
  onOpen: () => void
}) {
  const confirm = useConfirm()
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const [busy, setBusy] = useState(false)
  const summary = rowSummary(learn)
  const login = Boolean(
    (learn.recipe as { login?: unknown } | null | undefined)?.login,
  )
  const redo = async () => {
    const ok = await confirm({
      title: "Rifare l'accesso?",
      description:
        "Cancello l'accesso salvato e apro la finestra: accedi di nuovo tu.",
      confirmLabel: "Rifai accesso",
      destructive: false,
    })
    if (!ok) return
    setBusy(true)
    try {
      await SourcesService.redoLogin({ path: { source_id: learn.source_id } })
      queryClient.invalidateQueries({ queryKey: [K.learning] })
      onOpen()
    } catch (e) {
      if ((e as { response?: { status?: number } }).response?.status === 409)
        onOpen() // la finestra è già aperta: si apre quella esistente
      else showErrorToast(errorText(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div
      className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px]"
      data-testid="riga-apprendimento"
    >
      {summary && (
        <>
          <Badge tone={summary.tone}>{summary.label}</Badge>
          <Button size="sm" onClick={onOpen}>
            {summary.button}
          </Button>
        </>
      )}
      {!summary && login && (
        <span
          className={
            learn.session_saved ? "text-muted-foreground" : "text-warning"
          }
        >
          {accessLine(learn)}
        </span>
      )}
      {learn.captchas > 0 && (
        <span className="text-muted-foreground">
          CAPTCHA nell'ultimo apprendimento: {learn.captchas}
        </span>
      )}
      {learn.captchas_30d > 0 && (
        <span className="text-muted-foreground">
          · negli ultimi 30 giorni: {learn.captchas_30d}
        </span>
      )}
      {!summary && (
        <Button size="sm" variant="outline" onClick={onOpen}>
          {learn.status === "errore" || learn.status === "annullata"
            ? "Riprova"
            : "Rivedi le istruzioni"}
        </Button>
      )}
      {!summary && login && (
        <Button size="sm" variant="outline" disabled={busy} onClick={redo}>
          Rifai accesso
        </Button>
      )}
      {!summary && learn.session_saved && (
        <ForgetSession sourceId={learn.source_id} name={name} />
      )}
    </div>
  )
}
