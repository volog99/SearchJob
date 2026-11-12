// Obblighi NASpI e ADI (spec Obblighi del disoccupato §3): sostegni, calendario, convocazioni e registro.
// Dati sensibili: restano su questo computer e non vanno mai all'AI.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useState } from "react"

import {
  type ObligationDue,
  ObligationsService,
  ProfileDataService,
  type Support,
} from "@/client"
import DisabledHint from "@/components/Common/DisabledHint"
import { convocationHint } from "@/components/Common/disabledReasons"
import PageHeader from "@/components/Common/PageHeader"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import QueryState from "@/components/Common/QueryState"
import QuickChoices from "@/components/Common/QuickChoices"
import SaveIndicator from "@/components/Common/SaveIndicator"
import SflCard from "@/components/Obligations/SflCard"
import SummonsList from "@/components/Obligations/SummonsList"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import useActiveProfile from "@/hooks/useActiveProfile"
import useAutosave from "@/hooks/useAutosave"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDate, overdueText, romeDay } from "@/lib/dates"
import { runDownload, saveBlob } from "@/lib/download"
import { K, profileKey } from "@/lib/queryKeys"
import { handleError } from "@/utils"

export const Route = createFileRoute("/_layout/obblighi")({
  component: Obblighi,
  head: () => ({ meta: [{ title: "Obblighi - SearchJob" }] }),
})

const KINDS: { kind: "naspi" | "adi"; label: string }[] = [
  { kind: "naspi", label: "NASpI" },
  { kind: "adi", label: "ADI (Assegno di inclusione)" },
]
const DATES: Record<string, [string, string][]> = {
  naspi: [
    ["domanda", "Domanda presentata il"],
    ["inizio", "Inizio della prestazione"],
    ["psp", "Patto di servizio firmato il"],
    ["fine", "Fine del sostegno"],
  ],
  adi: [
    ["domanda", "Domanda presentata il"],
    ["pad", "PAD del nucleo firmato il"],
    ["attivabile", "Dichiarato «attivabile» il"],
    ["psp", "Patto di servizio firmato il"],
    ["servizi_sociali", "Ultimo incontro con i servizi sociali"],
    ["rinnovo", "Domanda di rinnovo"],
    ["fine", "Fine del sostegno"],
  ],
}
const STATE: Record<string, [string, "secondary" | "outline" | "destructive"]> =
  {
    da_fare: ["da fare", "outline"],
    fatto: ["fatto", "secondary"],
    in_ritardo: ["in ritardo", "destructive"],
  }
const it = (d: string) => formatDate(d) // giorno di Roma, non del browser (F10)

function Supports({
  profileId,
  value,
}: {
  profileId: string
  value: Support[]
}) {
  const queryClient = useQueryClient()
  const [draft, setDraftState] = useState<Support[]>(value)
  // si salva da solo poco dopo l'ultima modifica, come le Preferenze (G30): niente «Salva sostegni»
  const auto = useAutosave(async (json) => {
    await ObligationsService.putSupports({
      path: { profile_id: profileId },
      body: JSON.parse(json) as Support[],
    })
    for (const key of [K.supports, K.obligations])
      queryClient.invalidateQueries({ queryKey: [key] })
  }, 600)
  const setDraft = (next: Support[]) => {
    setDraftState(next)
    auto.change(JSON.stringify(next))
  }
  const find = (k: string) => draft.find((s) => s.kind === k)
  const toggle = (k: "naspi" | "adi") =>
    setDraft(
      find(k) ? draft.filter((s) => s.kind !== k) : [...draft, { kind: k }],
    )
  const setDate = (k: string, field: string, v: string) =>
    setDraft(
      draft.map((s) => (s.kind === k ? { ...s, [field]: v || null } : s)),
    )
  return (
    <Card data-testid="sostegni">
      <CardHeader>
        <CardTitle>Sostegni attivi</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {KINDS.map(({ kind, label }) => (
          <div key={kind} className="flex flex-col gap-2">
            <label className="flex min-h-11 items-center gap-2 font-medium">
              <input
                type="checkbox"
                checked={Boolean(find(kind))}
                onChange={() => toggle(kind)}
              />
              {label}
            </label>
            {find(kind) && (
              <div className="flex flex-wrap gap-3 pl-6">
                {DATES[kind].map(([field, text]) => (
                  <div key={field} className="flex flex-col gap-1">
                    <Label htmlFor={`${kind}-${field}`}>{text}</Label>
                    <Input
                      id={`${kind}-${field}`}
                      type="date"
                      className="w-44"
                      value={
                        ((find(kind) as Record<string, unknown>)?.[
                          field
                        ] as string) ?? ""
                      }
                      onChange={(e) => setDate(kind, field, e.target.value)}
                    />
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
        <SaveIndicator status={auto.state} onRetry={() => auto.flush()} />
      </CardContent>
    </Card>
  )
}

/** Riquadro «Prossima scadenza»: la prima non ancora fatta, con la data in mono. */
function NextDue({ rows }: { rows: ObligationDue[] }) {
  const next = rows
    .filter((d) => d.state !== "fatto")
    .sort((a, b) => a.due_on.localeCompare(b.due_on))[0]
  if (!next) return null
  return (
    <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 rounded-[10px] border border-border-strong bg-surface-2 px-4 py-3">
      <span className="text-[12px] font-medium tracking-wide text-muted-foreground uppercase">
        Prossima scadenza
      </span>
      <span className="font-mono text-lg tabular-nums">{it(next.due_on)}</span>
      <span className="text-sm">{next.title}</span>
      {next.where && (
        <span className="text-[13px] text-muted-foreground">{next.where}</span>
      )}
    </div>
  )
}

function Calendar({
  profileId,
  rows,
}: {
  profileId: string
  rows: ObligationDue[]
}) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const toggle = useMutation({
    mutationFn: (d: ObligationDue) => {
      const body = {
        kind: d.kind as "naspi" | "adi",
        key: d.key,
        due_on: d.due_on,
      }
      const path = { profile_id: profileId }
      return d.state === "fatto"
        ? ObligationsService.undoDone({ path, body })
        : ObligationsService.markDone({ path, body })
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.obligations] }),
  })
  if (!rows.length)
    return (
      <p className="text-sm text-muted-foreground">
        Nessuna scadenza: attiva un sostegno e inserisci la data della domanda.
      </p>
    )
  return (
    <div className="overflow-x-auto rounded-lg border">
      {/* sotto md ogni riga diventa un blocco a capo: niente scorrimento interno (G4) */}
      <table className="w-full text-sm md:min-w-[640px]">
        <thead className="max-md:hidden">
          <tr className="border-b text-left text-[12px] font-medium tracking-wide text-muted-foreground uppercase">
            <th className="p-3">Obbligo</th>
            <th className="p-3">Entro</th>
            <th className="p-3">Dove</th>
            <th className="p-3">Stato</th>
            <th className="p-3" />
          </tr>
        </thead>
        <tbody className="max-md:block">
          {rows.map((d) => (
            <tr
              key={`${d.kind}-${d.key}-${d.due_on}`}
              className="h-11 border-b max-md:flex max-md:h-auto max-md:flex-wrap max-md:items-center max-md:gap-x-2 max-md:px-2 max-md:py-2 [&>td]:max-md:p-1"
            >
              <td className="p-3 max-md:w-full">
                <b className="font-medium">{d.title}</b>
                <a
                  href={d.source}
                  target="_blank"
                  rel="noreferrer"
                  className="block text-xs underline touch:py-2.5"
                >
                  fonte ufficiale
                </a>
                {d.uncertain && (
                  <span className="block text-xs text-warning">
                    stima: verifica con il CPI o il CAF
                  </span>
                )}
              </td>
              <td className="p-3">
                {it(d.due_on)}
                {d.state !== "fatto" &&
                  overdueText(d.due_on, romeDay(new Date())) && (
                    <span className="block text-xs text-destructive">
                      {overdueText(d.due_on, romeDay(new Date()))}
                    </span>
                  )}
              </td>
              <td className="p-3 text-muted-foreground">{d.where}</td>
              <td className="p-3">
                <Badge variant={STATE[d.state][1]}>{STATE[d.state][0]}</Badge>
              </td>
              <td className="p-3">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={toggle.isPending}
                  onClick={() => toggle.mutate(d)}
                >
                  {d.state === "fatto" ? "Annulla" : "Segna fatto"}
                </Button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function SummonsForm({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [form, setForm] = useState({ at: "", place: "", note: "" })
  // «CPI di <zona>» proposto dalla zona delle Preferenze (spec Fase 10 §10.4)
  const prefs = useQuery({
    queryKey: profileKey(profileId, "preferences"),
    queryFn: () =>
      ProfileDataService.dataGetPreferences({
        path: { profile_id: profileId },
      }).then((r) => r.data),
  })
  const zone = (prefs.data as { zone?: string } | undefined)?.zone
  const add = useMutation({
    mutationFn: () =>
      ObligationsService.addSummons({
        path: { profile_id: profileId },
        body: {
          at: form.at,
          place: form.place || null,
          note: form.note || null,
        },
      }),
    onSuccess: () => {
      setForm({ at: "", place: "", note: "" })
      showSuccessToast(
        "Convocazione aggiunta: ti ricordo 7 giorni, 1 giorno prima e il giorno stesso",
      )
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: [K.journal] })
      queryClient.invalidateQueries({ queryKey: [K.summons, profileId] })
    },
  })
  return (
    <div className="flex flex-wrap items-end gap-3">
      <div className="flex flex-col gap-1">
        <Label htmlFor="convocazione-data">Data e ora</Label>
        <Input
          id="convocazione-data"
          type="datetime-local"
          value={form.at}
          onChange={(e) => setForm({ ...form, at: e.target.value })}
        />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="convocazione-luogo">Luogo</Label>
        <Input
          id="convocazione-luogo"
          placeholder="es. CPI di Bergamo"
          value={form.place}
          onChange={(e) => setForm({ ...form, place: e.target.value })}
        />
        {zone && !form.place && (
          <QuickChoices
            label="Luoghi frequenti"
            choices={[`CPI di ${zone}`, `Agenzia per il lavoro di ${zone}`]}
            onPick={(place) => setForm({ ...form, place })}
          />
        )}
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="convocazione-nota">Nota</Label>
        <Input
          id="convocazione-nota"
          value={form.note}
          onChange={(e) => setForm({ ...form, note: e.target.value })}
        />
      </div>
      <div className="flex flex-col gap-1">
        <Button
          onClick={() => add.mutate()}
          disabled={!form.at || add.isPending}
          aria-describedby={
            convocationHint(form.at) ? "convocazione-hint" : undefined
          }
        >
          Aggiungi convocazione
        </Button>
        <DisabledHint
          id="convocazione-hint"
          reason={convocationHint(form.at)}
        />
        {form.at && new Date(form.at).getTime() < Date.now() && (
          <p className="text-xs text-warning" role="status">
            La data è già passata: la convocazione resta nel diario, senza
            promemoria.
          </p>
        )}
      </div>
    </div>
  )
}

function Journal({ profileId }: { profileId: string }) {
  const [days, setDays] = useState(30)
  const [saved, setSaved] = useState(false) // spento: il PDF per il Centro per l'impiego resta essenziale
  const end = new Date()
  const start = new Date(end.getTime() - days * 86_400_000)
  const iso = romeDay
  const query = { start: iso(start), end: iso(end), saved_jobs: saved }
  const rows = useQuery({
    queryKey: [K.journal, profileId, days, saved],
    queryFn: () =>
      ObligationsService.getJournal({
        path: { profile_id: profileId },
        query,
      }).then(
        (r) =>
          r.data as {
            day: string
            kind: string
            who: string
            channel: string
            outcome: string
          }[],
      ),
  })
  const download = (fmt: "csv" | "pdf") =>
    runDownload(`registro:${fmt}`, async () => {
      const res = await ObligationsService.getJournal({
        path: { profile_id: profileId },
        query: { ...query, fmt },
        responseType: "blob",
      })
      saveBlob(res.data as unknown as Blob, `registro-attivita.${fmt}`)
    })
  return (
    <Card id="registro">
      <CardHeader>
        <CardTitle>Registro delle attività di ricerca</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <p className="text-xs text-muted-foreground">
          Formato non ufficiale, da mostrare al Centro per l'impiego.
        </p>
        <div className="flex flex-wrap items-end gap-2">
          <div className="flex flex-col gap-1">
            <Label htmlFor="registro-periodo">Periodo</Label>
            <select
              id="registro-periodo"
              className="h-9 rounded-md border bg-background px-2"
              value={days}
              onChange={(e) => setDays(Number(e.target.value))}
            >
              <option value={30}>Ultimo mese</option>
              <option value={90}>Ultimi 3 mesi</option>
              <option value={365}>Ultimo anno</option>
            </select>
          </div>
          <div className="flex h-9 items-center gap-2">
            <Switch
              id="registro-salvati"
              checked={saved}
              onCheckedChange={setSaved}
            />
            <Label htmlFor="registro-salvati">
              Mostra anche gli annunci salvati
            </Label>
          </div>
          <Button variant="outline" onClick={() => download("pdf")}>
            Scarica PDF
          </Button>
          <Button variant="outline" onClick={() => download("csv")}>
            Scarica CSV
          </Button>
        </div>
        <ul className="flex flex-col text-sm">
          {(rows.data ?? []).map((r, i) => (
            <li
              key={`${r.day}-${i}`}
              className="flex flex-wrap gap-3 border-b py-2"
            >
              <span className="w-24 text-muted-foreground">{it(r.day)}</span>
              <span className="w-32 font-medium">{r.kind}</span>
              <span className="flex-1">{r.who}</span>
              <span className="text-muted-foreground">{r.outcome}</span>
            </li>
          ))}
          {rows.data?.length === 0 && (
            <li className="text-muted-foreground">
              Nessuna attività nel periodo.
            </li>
          )}
        </ul>
      </CardContent>
    </Card>
  )
}

function Obblighi() {
  const { active, isLoading, isError } = useActiveProfile()
  const id = active?.id ?? ""
  const supports = useQuery({
    queryKey: [K.supports, id],
    queryFn: () =>
      ObligationsService.getSupports({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
  })
  const due = useQuery({
    queryKey: [K.obligations, id],
    queryFn: () =>
      ObligationsService.getObligations({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
  })
  if (isLoading || supports.isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        error={isError}
        what="Qui tieni il calendario degli obblighi NASpI e ADI."
      />
    )
  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        className="mb-0"
        title="Obblighi"
        subtitle="Scadenze di NASpI e ADI con promemoria. Restano solo su questo computer e non vanno mai all'AI."
      />
      <SflCard profileId={id} />
      {/* montato a dati letti e solo al cambio di profilo: col salvataggio automatico una chiave legata ai dati
          lo rimonterebbe a ogni salvataggio, perdendo l'indicatore e ciò che si sta scrivendo (G30) */}
      {supports.data && (
        <Supports key={id} profileId={id} value={supports.data} />
      )}
      <Card>
        <CardHeader>
          <CardTitle>Calendario</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <QueryState
            what="gli obblighi"
            loading={due.isLoading}
            error={due.error}
            onRetry={() => due.refetch()}
          >
            <NextDue rows={due.data ?? []} />
            <Calendar profileId={id} rows={due.data ?? []} />
          </QueryState>
          <h3 className="font-medium">Convocazioni</h3>
          <SummonsList profileId={id} />
          <SummonsForm profileId={id} />
        </CardContent>
      </Card>
      <Journal profileId={id} />
    </div>
  )
}
