import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useEffect, useRef, useState } from "react"
import { type AgentErrorOut, AgentErrorsService } from "@/client"
import DisabledHint from "@/components/Common/DisabledHint"
import { applyRuleHint } from "@/components/Common/disabledReasons"
import Technical from "@/components/Common/Technical"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDateTime } from "@/lib/dates"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import { SeverityBadge } from "./severity"

const UNKNOWN_ROLE = "sconosciuto"
const when = (value: string) => formatDateTime(value)

/** Scheda di un errore degli agenti AI: dati, ultime occorrenze, proposta di regola, Applica e Annulla. */
export default function AgentErrorCard({
  error,
  admin,
  profileId,
  roles,
}: {
  error: AgentErrorOut
  admin: boolean
  profileId: string
  roles: string[]
}) {
  const queryClient = useQueryClient()
  const { showErrorToast, showSuccessToast } = useCustomToast()
  const [text, setText] = useState(error.solution ?? "")
  const [role, setRole] = useState("")
  useEffect(() => setText(error.solution ?? ""), [error.solution])
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: [K.agentErrors] })
  const sending = useRef(false) // blocco immediato: «disabled» arriva solo al render successivo
  const options = {
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      sending.current = false
      refresh()
    },
  }
  const once = (run: () => void) => () => {
    if (sending.current) return
    sending.current = true
    run()
  }
  const propose = useMutation({
    mutationFn: () =>
      AgentErrorsService.proposeRule({
        path: { error_id: error.id },
        query: { profile_id: profileId },
      }),
    ...options,
  })
  const apply = useMutation({
    mutationFn: () =>
      AgentErrorsService.applyRule({
        path: { error_id: error.id },
        body: { text, role: role || null },
      }),
    onSuccess: () => showSuccessToast("Regola applicata al ruolo"),
    ...options,
  })
  const cancel = useMutation({
    mutationFn: () =>
      AgentErrorsService.cancelRule({ path: { error_id: error.id } }),
    ...options,
  })
  const solved = error.status === "risolto"
  const needsRole = error.role === UNKNOWN_ROLE
  const applyHint = applyRuleHint(text, needsRole, role, roles.length)
  const applyHintId = `applica-motivo-${error.id}`
  return (
    <Card data-testid="errore-agente">
      <CardContent className="flex flex-col gap-3 p-5 text-sm">
        <div className="flex flex-wrap items-center gap-2">
          <SeverityBadge value={error.severity} />
          <span className="font-semibold">{error.kind_label}</span>
          <span className="text-muted-foreground">
            · ruolo {error.role} · {error.count}{" "}
            {error.count === 1 ? "volta" : "volte"} · ultima{" "}
            {when(error.last_at)}
          </span>
          <span
            className={`ml-auto rounded-full px-2 py-0.5 text-xs ${solved ? "bg-success-soft text-success" : "bg-muted"}`}
          >
            {solved ? "Risolto" : "Aperto"}
          </span>
        </div>
        {error.repeated_after_rule && (
          <p className="text-warning">
            Ripetuto dopo la regola: va resa più precisa.
          </p>
        )}
        {error.samples.length > 0 && (
          <ul className="list-disc pl-5 text-muted-foreground">
            {error.samples.map((s, i) => (
              <li key={`${i}-${s}`}>{s}</li>
            ))}
          </ul>
        )}
        {error.proposal_reason && (
          <p className="text-muted-foreground">
            Perché: {error.proposal_reason}
          </p>
        )}
        {error.proposal_problem && (
          <p className="text-destructive">{error.proposal_problem}</p>
        )}
        <label className="flex flex-col gap-1">
          <span className="text-xs text-muted-foreground">
            Regola per il ruolo (si aggiunge alle sue istruzioni)
          </span>
          <textarea
            className="min-h-16 rounded-md border bg-background p-2"
            maxLength={300}
            value={text}
            onChange={(e) => setText(e.target.value)}
            disabled={!admin || solved}
            aria-label="Regola"
          />
        </label>
        {needsRole && admin && !solved && (
          <label className="flex flex-wrap items-center gap-2">
            <span>Ruolo a cui applicarla</span>
            <select
              className="rounded-md border bg-background p-1"
              value={role}
              onChange={(e) => setRole(e.target.value)}
              aria-label="Ruolo a cui applicarla"
            >
              <option value="">Scegli…</option>
              {roles.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
          </label>
        )}
        <div className="flex flex-wrap gap-2">
          {!solved && (
            <Button
              variant="outline"
              size="sm"
              disabled={!profileId || propose.isPending}
              onClick={once(() => propose.mutate())}
            >
              Proponi soluzione
              <Technical> (circa {error.propose_tokens} token)</Technical>
            </Button>
          )}
          {admin && !solved && (
            <Button
              size="sm"
              disabled={Boolean(applyHint) || apply.isPending}
              aria-describedby={applyHint ? applyHintId : undefined}
              onClick={once(() => apply.mutate())}
            >
              Applica
            </Button>
          )}
          {admin && !solved && (
            <DisabledHint id={applyHintId} reason={applyHint} />
          )}
          {admin && solved && (
            <Button
              variant="outline"
              size="sm"
              disabled={cancel.isPending}
              onClick={once(() => cancel.mutate())}
            >
              Annulla
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  )
}
