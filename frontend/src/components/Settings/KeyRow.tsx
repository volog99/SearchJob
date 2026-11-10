import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ChevronDown, ChevronRight } from "lucide-react"
import { useState } from "react"

import { type KeyOut, type KeyPatchIn, KeysService } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import {
  abbrev,
  alertUnit,
  amount,
  balanceText,
  exactNumber,
  formatDate,
  unpricedText,
} from "./keysFormat"
import { formatNumberInput, parseNumberInput } from "./numberInput"
import SubscriptionNotice from "./SubscriptionNotice"
import { errorReason, setSaveState } from "./useAppSettings"

type Offer = {
  id: string
  label?: string
  ok?: boolean | null
  caps?: string[]
  cost?: string | null
  best_for?: string[]
  new?: boolean
  missing?: boolean
}

export const KEYS_QUERY = ["keys"]

/** Token del mese (o richieste per le chiavi non AI) in forma breve, il numero esatto nel tooltip. */
function MonthUsage({ k }: { k: KeyOut }) {
  const m = k.usage.month
  if (k.kind === "servizio")
    return (
      <Tooltip>
        <TooltipTrigger asChild>
          <span className="text-sm text-muted-foreground">
            {abbrev(m.requests ?? 0)} richieste questo mese
          </span>
        </TooltipTrigger>
        <TooltipContent>
          {exactNumber(m.requests ?? 0)} richieste questo mese
        </TooltipContent>
      </Tooltip>
    )
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span className="text-sm text-muted-foreground">
          {abbrev(m.input_tokens ?? 0)} in · {abbrev(m.output_tokens ?? 0)} out
          questo mese
        </span>
      </TooltipTrigger>
      <TooltipContent>
        {exactNumber(m.input_tokens ?? 0)} token in entrata,{" "}
        {exactNumber(m.output_tokens ?? 0)} in uscita
      </TooltipContent>
    </Tooltip>
  )
}

function Status({ k }: { k: KeyOut }) {
  if (k.ok === true) return <Badge variant="secondary">Verificata</Badge>
  if (k.ok === false)
    return <Badge variant="destructive">{k.reason ?? "Non valida"}</Badge>
  if (k.reason) return <Badge variant="outline">{k.reason}</Badge>
  return <Badge variant="outline">Da verificare</Badge>
}

function OfferList({ offers }: { offers: Offer[] }) {
  if (!offers.length)
    return (
      <p className="text-sm text-muted-foreground">
        Premi «Verifica di nuovo» per vedere cosa offre questa chiave.
      </p>
    )
  return (
    <ul className="flex flex-col gap-1 text-sm">
      {offers.map((o) => (
        <li key={o.id} className="flex flex-wrap items-center gap-2">
          <span aria-hidden>
            {o.missing ? "–" : o.ok === false ? "✗" : o.ok ? "✓" : "?"}
          </span>
          <span className={o.missing ? "line-through" : ""}>
            {o.label ?? o.id}
          </span>
          {o.new && <Badge>nuovo</Badge>}
          {o.missing && <Badge variant="outline">non più disponibile</Badge>}
          {o.ok == null && !o.missing && (
            <span className="text-muted-foreground">da provare</span>
          )}
          {(o.caps ?? []).map((c) => (
            <Badge key={c} variant="outline" className="text-xs">
              {c}
            </Badge>
          ))}
          {o.cost && <span className="text-muted-foreground">{o.cost}</span>}
          {o.best_for?.length ? (
            <span className="text-muted-foreground">
              ottimo per: {o.best_for.join(", ")}
            </span>
          ) : null}
        </li>
      ))}
    </ul>
  )
}

function NumberSetting({
  id,
  label,
  value,
  onSave,
}: {
  id: string
  label: string
  value?: number | null
  onSave: (value: number | null) => void
}) {
  const [text, setText] = useState(formatNumberInput(value))
  const [error, setError] = useState<string | null>(null)
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor={id}>{label}</Label>
      <Input
        id={id}
        className="w-32"
        inputMode="decimal"
        value={text}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-errore` : undefined}
        onChange={(e) => setText(e.target.value)}
        onBlur={() => {
          const parsed = parseNumberInput(text)
          if ("error" in parsed) return setError(parsed.error) // niente salvataggio
          setError(null)
          if (parsed.value !== (value ?? null)) onSave(parsed.value)
        }}
      />
      {error && (
        <span id={`${id}-errore`} className="text-xs text-destructive">
          {error}
        </span>
      )}
    </div>
  )
}

/** Una chiave: chiusa mostra nome, saldo e token del mese; aperta il resto (§6.4–6.5). */
export default function KeyRow({
  k,
  canMoveFirst,
  open: startOpen = false,
}: {
  k: KeyOut
  canMoveFirst: boolean
  open?: boolean
}) {
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(startOpen)
  const [credit, setCredit] = useState(formatNumberInput(k.credit_loaded_eur))
  const [creditError, setCreditError] = useState<string | null>(null)
  const [label, setLabel] = useState(k.label)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const refresh = () => queryClient.invalidateQueries({ queryKey: KEYS_QUERY })
  const fail = (err: unknown, retry: () => void) =>
    setSaveState({ kind: "error", reason: errorReason(err), retry })
  const patch = useMutation({
    mutationFn: (body: KeyPatchIn) =>
      KeysService.patchKey({ path: { key_id: k.id }, body }),
    onMutate: () => setSaveState({ kind: "saving" }),
    onSuccess: () => setSaveState({ kind: "saved" }),
    onError: (err, body) => fail(err, () => patch.mutate(body)),
    onSettled: refresh,
  })
  const verify = useMutation({
    mutationFn: () => KeysService.verifySavedKey({ path: { key_id: k.id } }),
    onError: (err) => fail(err, () => verify.mutate()),
    onSettled: refresh,
  })
  const remove = useMutation({
    mutationFn: () => KeysService.deleteKey({ path: { key_id: k.id } }),
    onSettled: () => {
      refresh()
      queryClient.invalidateQueries({ queryKey: ["ai"] })
    },
  })
  const balance = balanceText(k)
  const offers = (k.offers ?? []) as Offer[]
  const panel = `chiave-${k.id}`
  const saveCredit = () => {
    const parsed = parseNumberInput(credit)
    if ("error" in parsed) return setCreditError(parsed.error) // niente salvataggio
    setCreditError(null)
    patch.mutate({ credit_loaded_eur: parsed.value })
  }
  const unpriced = unpricedText(k)
  return (
    <div className="rounded-lg border" data-testid="riga-chiave">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 p-3">
        <button
          type="button"
          className="flex items-center gap-2 text-left font-medium"
          aria-expanded={open}
          aria-controls={panel}
          onClick={() => setOpen(!open)}
        >
          {open ? (
            <ChevronDown className="size-4" />
          ) : (
            <ChevronRight className="size-4" />
          )}
          <span>{k.service_name}</span>
          <span className="font-normal text-muted-foreground">{k.label}</span>
        </button>
        {balance &&
          (balance.missing ? (
            <button
              type="button"
              className="text-sm underline"
              onClick={() => setOpen(true)}
            >
              {balance.text}
            </button>
          ) : (
            <span
              className={`text-sm ${balance.warn ? "text-amber-700" : ""}`}
              data-testid="saldo"
            >
              {balance.text}
            </span>
          ))}
        <MonthUsage k={k} />
        {unpriced && <span className="text-sm text-amber-700">{unpriced}</span>}
        <span className="ml-auto">
          <Status k={k} />
        </span>
      </div>
      {open && (
        <div id={panel} className="flex flex-col gap-4 border-t p-3">
          <OfferList offers={offers} />
          {k.subscription && <SubscriptionNotice terms={k.terms} />}
          <div className="grid gap-1 text-sm sm:grid-cols-3">
            {k.kind === "ai" ? (
              <>
                <span>
                  Da sempre: {exactNumber(k.usage.total.input_tokens ?? 0)} in ·{" "}
                  {exactNumber(k.usage.total.output_tokens ?? 0)} out
                </span>
                <span>
                  Chiamate del mese: {exactNumber(k.usage.month.calls ?? 0)}
                </span>
                <span>
                  Spesa del mese: {amount(k.usage.month.cost_eur ?? 0, "EUR")}
                </span>
              </>
            ) : (
              <span>
                Richieste da sempre: {exactNumber(k.usage.total.requests ?? 0)}
              </span>
            )}
            {k.checked_at && (
              <span className="text-muted-foreground">
                Ultima verifica: {formatDate(k.checked_at)}
              </span>
            )}
          </div>
          {k.kind === "ai" && !k.local && !k.subscription && (
            <div className="flex flex-wrap items-end gap-2">
              <div className="flex flex-col gap-1">
                <Label htmlFor={`credito-${k.id}`}>Credito caricato (€)</Label>
                <Input
                  id={`credito-${k.id}`}
                  className="w-32"
                  inputMode="decimal"
                  value={credit}
                  aria-invalid={creditError ? true : undefined}
                  onChange={(e) => setCredit(e.target.value)}
                />
                {creditError && (
                  <span className="text-xs text-destructive">
                    {creditError}
                  </span>
                )}
              </div>
              <Button variant="outline" onClick={saveCredit}>
                Ho ricaricato
              </Button>
              <span className="text-xs text-muted-foreground">
                {k.credit_loaded_at
                  ? `Stima dal ${formatDate(k.credit_loaded_at)}: credito meno la spesa da allora.`
                  : "Facoltativo: serve solo a stimare il saldo."}
              </span>
            </div>
          )}
          <div className="flex flex-wrap items-end gap-4">
            <NumberSetting
              id={`avviso-${k.id}`}
              label={`Avvisami sotto (${alertUnit(k)})`}
              value={k.alert_below}
              onSave={(v) => patch.mutate({ alert_below: v })}
            />
            {k.kind === "ai" && !k.local && !k.subscription && (
              <NumberSetting
                id={`budget-${k.id}`}
                label="Budget del mese (€)"
                value={k.monthly_budget_eur}
                onSave={(v) => patch.mutate({ monthly_budget_eur: v })}
              />
            )}
            <span className="text-xs text-muted-foreground">
              Facoltativi: vuoto = nessun avviso e nessun tetto.
            </span>
          </div>
          <div className="flex flex-wrap items-end gap-2">
            <div className="flex flex-col gap-1">
              <Label htmlFor={`nome-${k.id}`}>Nome</Label>
              <Input
                id={`nome-${k.id}`}
                className="w-48"
                value={label}
                onChange={(e) => setLabel(e.target.value)}
                onBlur={() =>
                  label.trim() &&
                  label !== k.label &&
                  patch.mutate({ label: label.trim() })
                }
              />
            </div>
            <Button
              variant="outline"
              disabled={verify.isPending}
              onClick={() => verify.mutate()}
            >
              {verify.isPending ? "Verifica…" : "Verifica di nuovo"}
            </Button>
            {canMoveFirst && (
              <Button
                variant="outline"
                onClick={() => patch.mutate({ first: true })}
              >
                Usa per prima
              </Button>
            )}
            {k.console && (
              <a
                href={k.console}
                target="_blank"
                rel="noreferrer"
                className="text-sm underline"
              >
                Apri la console
              </a>
            )}
            {confirmDelete ? (
              <span className="flex items-center gap-2 text-sm">
                Eliminare la chiave?
                <Button
                  size="sm"
                  variant="destructive"
                  onClick={() => remove.mutate()}
                >
                  Elimina
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setConfirmDelete(false)}
                >
                  Annulla
                </Button>
              </span>
            ) : (
              <Button
                variant="ghost"
                aria-label={`Elimina ${k.service_name} ${k.label}`}
                onClick={() => setConfirmDelete(true)}
              >
                Elimina
              </Button>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
