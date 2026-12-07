import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Check, LoaderCircle } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { type AgentErrorOut, AgentErrorsService } from "@/client"
import DisabledHint from "@/components/Common/DisabledHint"
import { applyRuleHint } from "@/components/Common/disabledReasons"
import Technical from "@/components/Common/Technical"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDateTime } from "@/lib/dates"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import { type RoleName, roleLabel } from "./roleLabel"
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
  roles: RoleName[]
}) {
  const queryClient = useQueryClient()
  const { showErrorToast, showSuccessToast } = useCustomToast()
  const [text, setText] = useState(error.solution ?? "")
  const [role, setRole] = useState("")
  const [writing, setWriting] = useState(false) // regola scritta a mano, senza proposta
  const [closed, setClosed] = useState(false) // «Annulla» sulla proposta: si richiude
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
    onMutate: () => setClosed(false),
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
  const name = roleLabel(error.role, roles)
  const editing = !solved && !closed && (writing || Boolean(error.solution))
  return (
    <div
      data-testid="errore-agente"
      className="flex items-start gap-3 border-t border-[var(--line)] px-4 py-3 text-sm"
    >
      <SeverityBadge value={error.severity} />
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <p className="font-medium">{error.kind_label}</p>
        {error.samples.map((s, i) => (
          <p key={`${i}-${s}`} className="text-foreground-secondary">
            {s}
          </p>
        ))}
        <p className="text-[13px] text-[var(--tx3)]">
          {name} · {when(error.last_at)} · {error.count}{" "}
          {error.count === 1 ? "volta" : "volte"}
        </p>
        {error.repeated_after_rule && (
          <p className="text-warning">
            Ripetuto dopo la regola: va resa più precisa.
          </p>
        )}
        {error.proposal_reason && (
          <p className="text-muted-foreground">
            Perché: {error.proposal_reason}
          </p>
        )}
        {error.proposal_problem && (
          <p className="text-destructive">{error.proposal_problem}</p>
        )}
        {solved && error.solution && (
          <p className="text-foreground-secondary">
            Regola attiva: «{error.solution}»
          </p>
        )}
        {propose.isPending && (
          <p role="status" className="flex items-center gap-2">
            <LoaderCircle
              aria-hidden
              className="size-4 motion-safe:animate-spin"
            />
            Il Correttore degli errori scrive una regola…
          </p>
        )}
        {editing && !propose.isPending && (
          <label className="mt-1 flex flex-col gap-1">
            <span className="text-xs text-muted-foreground">
              Regola per «{name}» (si aggiunge alle sue istruzioni)
            </span>
            <textarea
              className="min-h-16 rounded-md border bg-background p-2"
              maxLength={300}
              value={text}
              onChange={(e) => setText(e.target.value)}
              disabled={!admin}
              aria-label="Regola"
            />
          </label>
        )}
        {editing && needsRole && admin && (
          <div className="flex flex-wrap items-center gap-2">
            <span>Ruolo a cui applicarla</span>
            <Select value={role} onValueChange={setRole}>
              <SelectTrigger
                size="sm"
                className="w-52"
                aria-label="Ruolo a cui applicarla"
              >
                <SelectValue placeholder="Scegli…" />
              </SelectTrigger>
              <SelectContent>
                {roles.map((r) => (
                  <SelectItem key={r.role} value={r.role}>
                    {r.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        )}
        <div className="mt-1 flex flex-wrap items-center gap-2">
          {!solved && !editing && (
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
          {admin && !solved && !editing && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setClosed(false)
                setWriting(true)
              }}
            >
              Scrivi la regola
            </Button>
          )}
          {admin && editing && (
            <Button
              size="sm"
              disabled={Boolean(applyHint) || apply.isPending}
              aria-describedby={applyHint ? applyHintId : undefined}
              onClick={once(() => apply.mutate())}
            >
              Applica
            </Button>
          )}
          {editing && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setWriting(false)
                setClosed(true)
                setText(error.solution ?? "")
              }}
            >
              Annulla
            </Button>
          )}
          {admin && editing && (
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
      </div>
      <Badge tone={solved ? "success" : "neutral"}>
        {solved && <Check aria-hidden />}
        {solved ? "Risolto" : "Aperto"}
      </Badge>
    </div>
  )
}
