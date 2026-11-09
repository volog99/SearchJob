import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useRef, useState } from "react"

import { type AppSettingsIn, AppSettingsService } from "@/client"
import { catalogQuery } from "@/components/Common/catalogQuery"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useAuth from "@/hooks/useAuth"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

const NUMBERS = [
  [
    "score_threshold",
    "Soglia di punteggio",
    "Annunci da 0 a 100: sopra questa soglia ricevi una notifica",
  ],
  ["search_every_hours", "Ricerca ogni (ore)", ""],
  ["discovery_every_days", "Scoperta nuove fonti ogni (giorni)", ""],
  ["followup_days", "Giorni prima del sollecito", ""],
  [
    "daily_apply_cap",
    "Massimo candidature al giorno (vuoto = nessun limite)",
    "",
  ],
  ["min_apply_score", "Punteggio minimo per candidarsi (vuoto = nessuno)", ""],
  ["stale_days", "Annuncio vecchio dopo (giorni)", "Annunci affidabili"],
  ["stale_malus", "Malus annuncio vecchio", ""],
  ["repost_count", "Ripubblicazioni in 90 giorni per l'etichetta", ""],
  ["repost_malus", "Malus annuncio ripubblicato", ""],
  ["requirement_cap", "Punteggio massimo con un requisito mancante", ""],
  ["minimi_malus", "Malus sotto i minimi contrattuali", ""],
  ["protected_bonus", "Bonus annunci L. 68/99 compatibili", ""],
  ["keyword_cap", "Parole chiave dell'annuncio aggiunte al CV (massimo)", "CV"],
  [
    "style_max_rewritten",
    "Avviso di stile oltre questa % di frasi riscritte",
    "",
  ],
  [
    "style_max_length_delta",
    "Avviso di stile oltre questa % di frasi più lunghe o corte",
    "",
  ],
  [
    "system_search_monthly_cap_eur",
    "Tetto mensile di «Cerca con il sistema» (€)",
    "Vuoto = 1 €. Le ricerche negli elenchi del PC sono sempre gratis.",
  ],
] as const

export default function SearchApplySection() {
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const portalList = useQuery(catalogQuery("portali", "", "", 200)).data?.items
  const current = useQuery({
    queryKey: ["app-settings"],
    queryFn: () => AppSettingsService.readAppSettings().then((r) => r.data),
  })
  const [form, setForm] = useState<Record<string, string>>({})
  const [portals, setPortals] = useState<Record<string, boolean>>({})
  const [flags, setFlags] = useState({ notify: true, email: false })
  const [clause, setClause] = useState("automatica")
  const [spont, setSpont] = useState({ mode: "B", auto: false })
  const [results, setResults] = useState({ experiments: true, comment: true })
  const loaded = useRef(false)
  useEffect(() => {
    const d = current.data
    if (!d || loaded.current) return // una sola volta: un nuovo caricamento non cancella le modifiche
    loaded.current = true
    setForm(
      Object.fromEntries(
        NUMBERS.map(([k]) => [k, d[k] == null ? "" : String(d[k])]),
      ),
    )
    setPortals((d.portals ?? {}) as Record<string, boolean>)
    setFlags({
      notify: d.notify_above_threshold ?? true,
      email: d.weekly_summary_email ?? false,
    })
    setClause(d.privacy_clause ?? "automatica")
    setSpont({ mode: d.spont_mode ?? "B", auto: d.spont_auto_find ?? false })
    setResults({
      experiments: d.experiments_enabled ?? true,
      comment: d.ai_weekly_comment ?? true,
    })
  }, [current.data])
  const save = useMutation({
    mutationFn: () => {
      const body: Record<string, unknown> = Object.fromEntries(
        NUMBERS.map(([k]) => [k, form[k] === "" ? null : Number(form[k])]),
      )
      body.portals = portals
      body.notify_above_threshold = flags.notify
      body.weekly_summary_email = flags.email
      body.privacy_clause = clause
      body.spont_mode = spont.mode
      body.spont_auto_find = spont.auto
      body.experiments_enabled = results.experiments
      body.ai_weekly_comment = results.comment
      return AppSettingsService.putAppSettings({ body: body as AppSettingsIn })
    },
    onSuccess: () => showSuccessToast("Impostazioni salvate"),
    onError: handleError.bind(showErrorToast),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: ["app-settings"] }),
  })
  const admin = Boolean(user?.is_superuser)
  if (!current.data)
    return <p className="text-sm text-muted-foreground">Caricamento…</p>
  return (
    <Card>
      <CardHeader>
        <CardTitle>Ricerca e candidature</CardTitle>
      </CardHeader>
      <CardContent>
        <form
          className="grid gap-3 sm:grid-cols-2"
          onSubmit={(e) => {
            e.preventDefault()
            save.mutate()
          }}
        >
          {NUMBERS.map(([key, label, hint]) => (
            <div key={key} className="flex flex-col gap-1">
              <Label htmlFor={`as-${key}`}>{label}</Label>
              <Input
                id={`as-${key}`}
                inputMode="numeric"
                value={form[key] ?? ""}
                disabled={!admin}
                onChange={(e) => setForm({ ...form, [key]: e.target.value })}
              />
              {hint && (
                <span className="text-xs text-muted-foreground">{hint}</span>
              )}
            </div>
          ))}
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={flags.notify}
              disabled={!admin}
              onChange={(e) => setFlags({ ...flags, notify: e.target.checked })}
            />
            Notifica per gli annunci sopra soglia
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={flags.email}
              disabled={!admin}
              onChange={(e) => setFlags({ ...flags, email: e.target.checked })}
            />
            Riepilogo settimanale anche via email
          </label>
          <label className="flex flex-col gap-1 text-sm sm:col-span-2">
            Candidature spontanee: invio
            <select
              className="w-72 rounded-md border px-2 py-1"
              value={spont.mode}
              disabled={!admin}
              onChange={(e) => setSpont({ ...spont, mode: e.target.value })}
            >
              <option value="B">Approvo io a gruppi (consigliato)</option>
              <option value="C">Automatico, con intervalli casuali</option>
            </select>
          </label>
          <label className="flex items-center gap-2 text-sm sm:col-span-2">
            <input
              type="checkbox"
              checked={spont.auto}
              disabled={!admin}
              onChange={(e) => setSpont({ ...spont, auto: e.target.checked })}
            />
            Cerca nuove aziende in automatico ogni 30 giorni
          </label>
          <label className="flex items-center gap-2 text-sm sm:col-span-2">
            <input
              type="checkbox"
              checked={results.experiments}
              disabled={!admin}
              onChange={(e) =>
                setResults({ ...results, experiments: e.target.checked })
              }
            />
            Esperimenti A/B sulle candidature
          </label>
          <label className="flex items-center gap-2 text-sm sm:col-span-2">
            <input
              type="checkbox"
              checked={results.comment}
              disabled={!admin}
              onChange={(e) =>
                setResults({ ...results, comment: e.target.checked })
              }
            />
            Osservazioni dell'Assistente nel riepilogo settimanale
          </label>
          <label className="flex flex-col gap-1 text-sm sm:col-span-2">
            Clausola privacy nel CV
            <select
              className="w-72 rounded-md border px-2 py-1"
              value={clause}
              disabled={!admin}
              onChange={(e) => setClause(e.target.value)}
            >
              <option value="automatica">
                Automatica (solo se l'annuncio la chiede)
              </option>
              <option value="sempre">Sempre</option>
              <option value="mai">Mai</option>
            </select>
          </label>
          <fieldset className="text-sm sm:col-span-2">
            <legend className="font-medium">Portali di lavoro</legend>
            <p className="text-amber-700">
              ⚠ I termini di questi portali vietano l'automazione: l'account
              rischia restrizioni. SearchJob prepara CV e lettera e apre la
              pagina; l'invio resta a te.
            </p>
            {(portalList ?? []).map((p) => (
              <label key={p.id} className="mr-4 inline-flex items-center gap-1">
                <input
                  type="checkbox"
                  checked={Boolean(portals[p.id])}
                  disabled={!admin}
                  onChange={(e) =>
                    setPortals({ ...portals, [p.id]: e.target.checked })
                  }
                />
                {p.label}
              </label>
            ))}
          </fieldset>
          {admin ? (
            <Button
              type="submit"
              className="self-start"
              disabled={save.isPending}
            >
              Salva impostazioni
            </Button>
          ) : (
            <p className="text-sm text-muted-foreground">
              Solo l'amministratore può modificarle.
            </p>
          )}
        </form>
      </CardContent>
    </Card>
  )
}
