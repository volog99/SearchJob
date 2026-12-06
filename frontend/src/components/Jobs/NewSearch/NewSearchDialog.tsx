// Finestra «Nuova ricerca» (spec ridisegno §3.1, F12-F13): costruttore a gruppi, stima «≈ N annunci», filtri attivi come
// chip, nome, periodicità e avviso. Ogni campo è facoltativo: vuoto vuol dire «come nel profilo e nelle Preferenze».
// Salva solo ciò che la persona ha cambiato; «Avvia ricerca» salva (se serve) e lancia la ricerca con quei filtri.
import { keepPreviousData, useQuery } from "@tanstack/react-query"
import { useEffect, useState } from "react"
import { toast } from "sonner"

import {
  CareerService,
  ProfileDataService,
  SavedSearchesService,
  type SavedSearchOut,
} from "@/client"
import { radioKeyHandler } from "@/components/Common/radioKeys"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import useSavedSearches from "@/hooks/useSavedSearches"
import type { JobFilters } from "@/lib/jobFilters"
import { K, profileKey } from "@/lib/queryKeys"
import { minScoreForVote, voteFromScore } from "@/lib/vote"
import {
  activeChips,
  autoName,
  CONTRACTS,
  DAYS,
  type Draft,
  draftFromFilters,
  EMPTY_DRAFT,
  FREQUENCIES,
  type Frequency,
  filtersFromDraft,
  RADII,
  removeChip,
} from "./draft"
import {
  ChoiceChips,
  Field,
  Group,
  NumberField,
  ScrollHint,
  TagField,
} from "./fields"

type Props = {
  open: boolean
  onOpenChange: (open: boolean) => void
  profileId: string
  /** Ricerca salvata da modificare; senza, se ne crea una nuova. */
  editing?: SavedSearchOut | null
  /** Filtri con cui aprire la finestra (es. quelli della barra degli Annunci). */
  initialFilters?: JobFilters
  sources?: string[]
  running: boolean
  /** Avvia la ricerca di sempre (nessun filtro da salvare). */
  onStart: () => void
  /** Avvia la ricerca di una ricerca salvata. */
  onStartSaved: (id: string) => void
}

type GroupId = "cosa" | "dove" | "paga" | "fonti"
const GROUPS: {
  id: GroupId
  title: string
  summary: string
  keys: (keyof Draft)[]
}[] = [
  {
    id: "cosa",
    title: "Cosa, in dettaglio",
    summary: "Parole da escludere, tipo di contratto",
    keys: ["escludi", "contratto"],
  },
  {
    id: "dove",
    title: "Dove e tragitto",
    summary: "Tragitto massimo, solo remoto",
    keys: ["minuti", "remoto"],
  },
  {
    id: "paga",
    title: "Stipendio e voto",
    summary: "Stipendio minimo, voto minimo",
    keys: ["ral", "punteggio"],
  },
  {
    id: "fonti",
    title: "Fonti e tempo",
    summary: "Una fonte sola, data di pubblicazione",
    keys: ["fonte", "giorni"],
  },
]

const filled = (d: Draft, k: keyof Draft) => {
  const v = d[k]
  return Array.isArray(v) ? v.length > 0 : Boolean(v)
}

function useDebounced<T>(value: T, ms = 300): T {
  const [v, setV] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms)
    return () => clearTimeout(t)
  }, [value, ms])
  return v
}

function Form(p: Props) {
  const { create, update } = useSavedSearches(p.profileId)
  const prefs = useQuery({
    queryKey: profileKey(p.profileId, "preferences"),
    queryFn: () =>
      ProfileDataService.dataGetPreferences({
        path: { profile_id: p.profileId },
      }).then((r) => r.data),
    enabled: Boolean(p.profileId),
  })
  const profileRoles = (prefs.data?.roles_wanted ?? []).filter(Boolean)
  const defaults = {
    zone: prefs.data?.zone ?? undefined,
    radius: prefs.data?.radius_km ?? undefined,
    roles: profileRoles,
  }
  // mestieri vicini a quelli del profilo (ESCO, calcolati sul PC): proposte a un clic, la stessa richiesta del Profilo
  const related = useQuery({
    queryKey: profileKey(p.profileId, "related-roles", null),
    queryFn: () =>
      CareerService.getRelatedRoles({
        path: { profile_id: p.profileId },
        query: { role: null },
      }).then((r) => r.data),
    enabled: Boolean(p.profileId),
    staleTime: 5 * 60_000,
    retry: false,
  })
  const suggested = [
    ...new Set([
      ...profileRoles,
      ...(related.data?.items ?? []).map((i) => i.label ?? "").filter(Boolean),
    ]),
  ].slice(0, 6)
  // il raggio delle Preferenze è sempre tra le scelte, così si vede quale vale a campo vuoto
  const radii = [
    ...new Set([...RADII, ...(defaults.radius ? [defaults.radius] : [])]),
  ].sort((a, b) => a - b)
  const base = p.editing?.filters ?? p.initialFilters ?? {}
  const [draft, setDraft] = useState<Draft>(() => draftFromFilters(base))
  const [seeded, setSeeded] = useState(Boolean(p.editing || p.initialFilters))
  // le mansioni del profilo arrivano dopo: la prima volta si propongono come scelte già fatte
  useEffect(() => {
    if (seeded || !prefs.isSuccess) return
    setSeeded(true)
    if (profileRoles.length)
      setDraft((d) => (d.ruoli.length ? d : { ...d, ruoli: profileRoles }))
  }, [seeded, prefs.isSuccess, profileRoles])
  const [open, setOpen] = useState<Record<GroupId, boolean>>(() => {
    const d = draftFromFilters(base)
    return Object.fromEntries(
      GROUPS.map((g) => [g.id, g.keys.some((k) => filled(d, k))]),
    ) as Record<GroupId, boolean>
  })
  const [name, setName] = useState(p.editing?.name ?? "")
  const [frequency, setFrequency] = useState<Frequency>(
    p.editing?.frequency ?? "manuale",
  )
  const [alert, setAlert] = useState(p.editing?.alert ?? false)
  const set = (patch: Partial<Draft>) => setDraft((d) => ({ ...d, ...patch }))
  const pickFrequency = (f: Frequency) => {
    if (frequency === "manuale" && f !== "manuale") setAlert(true) // la prima volta l'avviso parte acceso
    setFrequency(f)
  }

  const filters = filtersFromDraft(draft, profileRoles)
  const debounced = useDebounced(JSON.stringify(filters))
  const estimate = useQuery({
    queryKey: [K.searchEstimate, p.profileId, debounced],
    queryFn: () =>
      SavedSearchesService.searchesSearchEstimate({
        path: { profile_id: p.profileId },
        body: { filters: JSON.parse(debounced) },
      }).then((r) => r.data),
    enabled: Boolean(p.profileId),
    placeholderData: keepPreviousData,
  })
  const chips = activeChips(draft, profileRoles, defaults)
  const typedName = name.trim()
  const finalName = typedName || autoName(draft, defaults)
  const saving = create.isPending || update.isPending
  const edited = Object.keys(filters).length > 0 // le mansioni del profilo lasciate come sono non contano

  const persist = async (): Promise<SavedSearchOut> => {
    const body = { filters, frequency, alert: alert && frequency !== "manuale" }
    if (p.editing)
      return update.mutateAsync({ id: p.editing.id, name: finalName, ...body })
    return create.mutateAsync({ name: finalName, ...body })
  }
  const onSave = async () => {
    try {
      const saved = await persist()
      toast(
        p.editing
          ? `Ricerca «${saved.name}» aggiornata`
          : `Ricerca «${saved.name}» salvata: la trovi in Le mie ricerche`,
      )
      p.onOpenChange(false)
    } catch {
      toast.error("Non sono riuscito a salvare la ricerca: riprova.")
    }
  }
  const onRun = async () => {
    const nothingToSave =
      !p.editing && !edited && !typedName && frequency === "manuale"
    if (nothingToSave) {
      p.onStart()
      p.onOpenChange(false)
      return
    }
    try {
      const saved = await persist()
      p.onStartSaved(saved.id)
      p.onOpenChange(false)
    } catch {
      toast.error("Non sono riuscito a salvare la ricerca: riprova.")
    }
  }
  const clearAll = () => {
    const old = draft
    setDraft({ ...EMPTY_DRAFT })
    toast("Filtri tolti: cerco con il profilo", {
      action: { label: "Annulla", onClick: () => setDraft(old) },
    })
  }
  const est = estimate.data
  const vote = draft.punteggio ? voteFromScore(draft.punteggio) : undefined

  return (
    <form
      className="grid min-h-0 gap-6 md:grid-cols-[1fr_320px]"
      onSubmit={(e) => {
        e.preventDefault()
        void onRun()
      }}
    >
      <div className="flex max-h-[62vh] min-h-0 flex-col gap-3 overflow-y-auto pr-1">
        <section
          aria-label="Cosa, dove, entro quanto"
          className="flex flex-col gap-4 rounded-[10px] border bg-card p-4"
        >
          <TagField
            label="Cosa (le mansioni vengono dal profilo)"
            placeholder="Scrivi una mansione, poi Invio"
            values={draft.ruoli}
            onChange={(ruoli) => set({ ruoli })}
            suggestions={suggested}
            suggestionsLabel="Aggiungi:"
          />
          <div className="grid gap-4 sm:grid-cols-2">
            <Field
              label="Dove: comune di partenza"
              help={
                defaults.zone
                  ? `Vuoto: ${defaults.zone}, dalle Preferenze.`
                  : "Vuoto: la zona del profilo o delle Preferenze."
              }
            >
              <Input
                aria-label="Comune di partenza"
                value={draft.luogo}
                placeholder={defaults.zone ?? "es. Bologna"}
                onChange={(e) => set({ luogo: e.target.value })}
              />
            </Field>
            <Field
              label="Entro quanto"
              help={
                defaults.radius
                  ? `Vuoto: ${defaults.radius} km, dalle Preferenze.`
                  : "Vuoto: nessun limite di distanza."
              }
            >
              <ChoiceChips
                label="Distanza in chilometri"
                options={radii}
                defaultValue={defaults.radius}
                value={draft.raggio}
                onChange={(raggio) => set({ raggio })}
                format={(n) => `${n} km`}
              />
            </Field>
          </div>
        </section>
        <h3 className="px-1 text-[13px] font-semibold text-muted-foreground">
          Altri filtri
        </h3>
        {GROUPS.map((g) => (
          <Group
            key={g.id}
            title={g.title}
            summary={g.summary}
            count={chips.filter((c) => g.keys.includes(c.key)).length}
            open={open[g.id]}
            onToggle={() => setOpen((o) => ({ ...o, [g.id]: !o[g.id] }))}
          >
            {g.id === "cosa" && (
              <>
                <TagField
                  label="Parole da escludere in più"
                  placeholder="es. picking a cottimo"
                  values={draft.escludi}
                  onChange={(escludi) => set({ escludi })}
                />
                <Field
                  label="Tipo di contratto"
                  help="Vuoto: tutti i contratti."
                >
                  <ChoiceChips
                    label="Tipo di contratto"
                    options={CONTRACTS}
                    value={draft.contratto}
                    onChange={(contratto) => set({ contratto })}
                  />
                </Field>
              </>
            )}
            {g.id === "dove" && (
              <>
                <NumberField
                  label="Tragitto massimo"
                  unit="minuti"
                  placeholder="45"
                  value={draft.minuti}
                  onChange={(minuti) => set({ minuti })}
                  help="Vuoto: il tragitto delle Preferenze. Gli annunci senza tragitto calcolato restano."
                />
                <div className="flex items-center gap-3">
                  <Switch
                    id="nr-remoto"
                    checked={draft.remoto}
                    onCheckedChange={(remoto) => set({ remoto })}
                  />
                  <Label htmlFor="nr-remoto">Solo lavoro da remoto</Label>
                </div>
              </>
            )}
            {g.id === "paga" && (
              <>
                <NumberField
                  label="Stipendio minimo"
                  unit="€ lordi l'anno"
                  placeholder="20000"
                  value={draft.ral}
                  onChange={(ral) => set({ ral })}
                  help="Vuoto: includo anche gli annunci senza stipendio."
                />
                <Field
                  label="Voto minimo"
                  help="Sotto, gli annunci restano in elenco senza avviso."
                >
                  <ChoiceChips
                    label="Voto minimo"
                    options={[5, 6, 7, 8, 9]}
                    value={vote}
                    onChange={(v) =>
                      set({ punteggio: v ? minScoreForVote(v) : undefined })
                    }
                    format={(n) => `${n}`}
                  />
                </Field>
              </>
            )}
            {g.id === "fonti" && (
              <>
                <Field label="Fonte" help="Vuoto: tutte le fonti attive.">
                  {(p.sources ?? []).length > 0 ? (
                    <ChoiceChips
                      label="Fonte"
                      options={p.sources ?? []}
                      value={draft.fonte}
                      onChange={(fonte) => set({ fonte })}
                    />
                  ) : (
                    <p className="text-[13px] text-muted-foreground">
                      Nessuna fonte ha ancora dato annunci.
                    </p>
                  )}
                </Field>
                <Field
                  label="Pubblicati negli ultimi"
                  help="Adzuna lo chiede alla fonte; per le altre vale sugli annunci già raccolti."
                >
                  <ChoiceChips
                    label="Data di pubblicazione"
                    options={DAYS}
                    value={draft.giorni}
                    onChange={(giorni) => set({ giorni })}
                    format={(n) => (n === 1 ? "24 ore" : `${n} giorni`)}
                  />
                </Field>
              </>
            )}
          </Group>
        ))}
      </div>

      <ScrollHint
        label="Riepilogo della ricerca"
        className="flex max-h-[62vh] min-h-0 flex-col gap-4 overflow-y-auto"
      >
        <div className="rounded-[10px] border bg-card p-4" aria-live="polite">
          <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
            Annunci stimati
          </p>
          <p
            data-testid="stima"
            className="mt-1 font-mono text-[28px] leading-8 font-semibold tabular-nums"
          >
            {est ? `≈ ${est.count}` : "…"}
          </p>
          <p className="mt-1 text-[13px] text-muted-foreground">
            {est && est.total === 0
              ? "Ancora nessun annuncio raccolto: la stima arriva dopo la prima ricerca."
              : est
                ? `tra i ${est.total} già raccolti${est.sources ? `; la ricerca ne cerca di nuovi in ${est.sources} ${est.sources === 1 ? "fonte attiva" : "fonti attive"}` : ""}.`
                : "Conto gli annunci già raccolti…"}
          </p>
        </div>
        <div>
          <div className="mb-2 flex items-center justify-between">
            <h3 className="text-sm font-semibold">Filtri attivi</h3>
            {chips.length > 0 && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={clearAll}
              >
                Togli tutti
              </Button>
            )}
          </div>
          {chips.length === 0 ? (
            <p className="text-[13px] text-muted-foreground">
              Nessuno: cerco con il profilo e le Preferenze.
            </p>
          ) : (
            <ul className="flex flex-wrap gap-2" aria-label="Filtri attivi">
              {chips.map((c) => (
                <li
                  key={`${c.key}:${c.value}`}
                  className="inline-flex h-8 items-center gap-1 rounded-full border border-primary bg-primary/10 pl-3 text-[13px]"
                >
                  {c.label}
                  <button
                    type="button"
                    aria-label={`Togli il filtro ${c.label}`}
                    className="mr-1 grid size-6 place-items-center rounded-full hover:bg-surface-2"
                    onClick={() =>
                      setDraft((d) => removeChip(d, c.key, c.value))
                    }
                  >
                    ×
                  </button>
                </li>
              ))}
            </ul>
          )}
          {draft.ruoli.length === 0 && (
            <p className="mt-2 text-[13px] text-muted-foreground">
              Nessuna mansione: cerco quelle del profilo e delle Preferenze.
            </p>
          )}
        </div>
        <div className="flex flex-col gap-3 rounded-[10px] border bg-card p-4">
          <h3 className="text-sm font-semibold">Salva per ripeterla</h3>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="nr-nome">Nome</Label>
            <Input
              id="nr-nome"
              value={name}
              maxLength={80}
              placeholder={autoName(draft, defaults)}
              onChange={(e) => setName(e.target.value)}
            />
          </div>
          <Field label="Quando ripeterla">
            <div
              role="radiogroup"
              aria-label="Quando ripeterla"
              className="flex flex-wrap gap-2"
            >
              {FREQUENCIES.map((f, i) => (
                // biome-ignore lint/a11y/useSemanticElements: gruppo di pulsanti «radio» ARIA con frecce (come nel prototipo)
                <button
                  key={f.value}
                  type="button"
                  role="radio"
                  aria-checked={frequency === f.value}
                  tabIndex={frequency === f.value ? 0 : -1}
                  className={`inline-flex h-8 items-center rounded-full border px-3 text-[13px] touch:h-10 ${
                    frequency === f.value
                      ? "border-primary bg-primary/10"
                      : "border-border-strong bg-card text-foreground-secondary hover:bg-surface-2"
                  }`}
                  onKeyDown={radioKeyHandler(i, FREQUENCIES.length, (n) =>
                    pickFrequency(FREQUENCIES[n].value),
                  )}
                  onClick={() => pickFrequency(f.value)}
                >
                  {f.label}
                </button>
              ))}
            </div>
          </Field>
          <div className="flex items-start gap-3">
            <Switch
              id="nr-avviso"
              checked={alert && frequency !== "manuale"}
              disabled={frequency === "manuale"}
              aria-describedby={
                frequency === "manuale" ? "nr-avviso-aiuto" : undefined
              }
              onCheckedChange={setAlert}
            />
            <div className="flex flex-col gap-1">
              <Label htmlFor="nr-avviso">
                Avvisami quando ci sono annunci nuovi sopra la soglia
              </Label>
              {frequency === "manuale" && (
                <p
                  id="nr-avviso-aiuto"
                  className="text-xs text-muted-foreground"
                >
                  Con «Solo a mano» la lanci tu e vedi subito i risultati:
                  niente avvisi.
                </p>
              )}
            </div>
          </div>
        </div>
        <p className="text-xs text-muted-foreground">
          Mansioni, luogo, distanza e giorni guidano la ricerca presso le fonti;
          gli altri filtri restringono gli annunci che vedi.
        </p>
      </ScrollHint>

      <DialogFooter className="md:col-span-2">
        <span className="mr-auto self-center text-xs text-muted-foreground">
          {p.editing
            ? "Le modifiche valgono anche per le prossime volte."
            : "Salvala per ripeterla senza reinserire i filtri."}
        </span>
        <Button
          type="button"
          variant="ghost"
          onClick={() => p.onOpenChange(false)}
        >
          Annulla
        </Button>
        <Button
          type="button"
          variant="secondary"
          disabled={saving}
          onClick={() => void onSave()}
        >
          {p.editing ? "Salva le modifiche" : "Salva ricerca"}
        </Button>
        <Button type="submit" disabled={saving || p.running}>
          {p.running ? "Ricerca in corso…" : "Avvia ricerca"}
        </Button>
      </DialogFooter>
    </form>
  )
}

export default function NewSearchDialog(p: Props) {
  return (
    <Dialog open={p.open} onOpenChange={p.onOpenChange}>
      <DialogContent className="max-w-[min(960px,calc(100vw-2rem))] sm:max-w-[960px]">
        <DialogHeader>
          <DialogTitle>
            {p.editing ? "Modifica la ricerca" : "Nuova ricerca"}
          </DialogTitle>
          <DialogDescription>
            {p.editing
              ? `«${p.editing.name}»`
              : "Ogni campo è facoltativo: vuoto vuol dire «come nel profilo e nelle Preferenze»."}
          </DialogDescription>
        </DialogHeader>
        {p.open && <Form {...p} />}
      </DialogContent>
    </Dialog>
  )
}
