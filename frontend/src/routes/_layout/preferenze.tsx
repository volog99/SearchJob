import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute, Link } from "@tanstack/react-router"
import { useEffect, useState } from "react"

import { type Preferences, ProfileDataService } from "@/client"
import CatalogPicker from "@/components/Common/CatalogPicker"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import {
  type CatalogValue,
  fromLabels,
  toLabels,
} from "@/components/Common/catalogValue"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import PresetInput from "@/components/Common/PresetInput"
import ZonePicker from "@/components/Common/ZonePicker"
import CommuteSection from "@/components/Preferences/CommuteSection"
import ProtectedCategory from "@/components/Profile/ProtectedCategory"
import { minMaxError, typedNumber } from "@/components/Settings/numberInput"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useActiveProfile from "@/hooks/useActiveProfile"
import useCustomToast from "@/hooks/useCustomToast"
import { CONTRACTS, SCHEDULES } from "@/lib/workOptions"
import { handleError } from "@/utils"

export const Route = createFileRoute("/_layout/preferenze")({
  component: PreferenzePage,
  head: () => ({ meta: [{ title: "Preferenze di ricerca - SearchJob" }] }),
})

type ListKey =
  | "roles_wanted"
  | "roles_excluded"
  | "sectors_wanted"
  | "sectors_excluded"
  | "companies_excluded"
  | "agencies_excluded"

function ListField({
  id,
  label,
  hint,
  type,
  systemSearch,
  value,
  onChange,
}: {
  id: string
  label: string
  hint?: string
  type: string | null
  systemSearch?: boolean
  value: string[] | string
  onChange: (v: string[]) => void
}) {
  // valori locali: tengono il segno «personalizzato» finché la pagina è aperta
  const [vals, setVals] = useState<CatalogValue[]>(fromLabels(value))
  const saved = JSON.stringify(toLabels(fromLabels(value)))
  useEffect(() => {
    setVals((cur) =>
      JSON.stringify(toLabels(cur)) === saved
        ? cur
        : fromLabels(JSON.parse(saved) as string[]),
    )
  }, [saved])
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor={id}>{label}</Label>
      <CatalogPicker
        id={id}
        type={type}
        multiple
        systemSearch={systemSearch}
        placeholder={type ? "Cerca o scrivi…" : "Scrivi un nome…"}
        value={vals}
        onChange={(v) => {
          setVals(v)
          onChange(toLabels(v))
        }}
      />
      {hint && <span className="text-xs text-muted-foreground">{hint}</span>}
    </div>
  )
}

function Checks({
  legend,
  options,
  value,
  onChange,
}: {
  legend: string
  options: string[]
  value: string[]
  onChange: (v: string[]) => void
}) {
  return (
    <fieldset className="flex flex-wrap gap-2">
      <legend className="mb-1 text-sm font-medium">{legend}</legend>
      {options.map((o) => (
        <label
          key={o}
          className="flex min-h-10 cursor-pointer items-center gap-2 rounded-md border px-3 text-sm"
        >
          <input
            type="checkbox"
            checked={value.includes(o)}
            onChange={(e) =>
              onChange(
                e.target.checked ? [...value, o] : value.filter((x) => x !== o),
              )
            }
          />
          {o}
        </label>
      ))}
    </fieldset>
  )
}

function PreferenzePage() {
  const { active, isLoading, isError } = useActiveProfile()
  const id = active?.id ?? ""
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const confirm = useConfirm()
  const { data } = useQuery({
    queryKey: ["profile", id, "preferences"],
    queryFn: () =>
      ProfileDataService.dataGetPreferences({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
  })
  const [prefs, setPrefs] = useState<Preferences>({})
  useEffect(() => setPrefs(data ?? {}), [data])
  const set = (patch: Partial<Preferences>) => setPrefs({ ...prefs, ...patch })
  const list = (k: ListKey) => toLabels(fromLabels(prefs[k]))
  const num = (v: string, previous?: number | null) => typedNumber(v, previous)
  const salaryError = minMaxError(prefs.salary_min, prefs.salary_max)
  const save = useMutation({
    mutationFn: (body: Preferences) =>
      ProfileDataService.dataPutPreferences({ path: { profile_id: id }, body }),
    onSuccess: () => showSuccessToast("Preferenze salvate"),
    onError: handleError.bind(showErrorToast),
    onSettled: () =>
      queryClient.invalidateQueries({
        queryKey: ["profile", id, "preferences"],
      }),
  })
  if (isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        error={isError}
        what="Con le preferenze SearchJob scarta gli annunci che non vuoi e ordina gli altri."
      />
    )
  if (data === undefined)
    // prima i dati, poi il modulo: ciò che si scrive non viene cancellato dal caricamento
    return <PageLoading />
  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-5">
      <Link to="/profilo" className="text-sm text-primary touch:py-2.5">
        ← Torna al profilo
      </Link>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Preferenze di ricerca</h1>
          <p className="text-muted-foreground">
            Tutto è facoltativo. Un campo vuoto significa «nessun limite».
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            variant="outline"
            onClick={async () => {
              if (
                !(await confirm({
                  title: "Azzerare tutte le preferenze?",
                  description:
                    "La ricerca userà i ruoli dedotti dal profilo, senza limiti.",
                  confirmLabel: "Azzera tutto",
                }))
              )
                return
              setPrefs({})
              save.mutate({})
            }}
          >
            Azzera tutto
          </Button>
          <Button
            onClick={() => save.mutate(prefs)}
            disabled={save.isPending || !!salaryError}
            aria-describedby={salaryError ? "smax-err" : undefined}
          >
            Salva
          </Button>
        </div>
      </div>
      <p className="rounded-lg bg-primary/5 p-3 text-sm">
        Nessuna preferenza? Va benissimo: la ricerca usa i ruoli dedotti dal
        profilo. Le esclusioni scartano sempre l'annuncio; tutto il resto alza o
        abbassa solo il punteggio.
      </p>
      <Card>
        <CardHeader>
          <CardTitle>Ruoli</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2 [&>*]:min-w-0">
          <ListField
            id="rw"
            label="Ruoli che mi interessano"
            type="ruoli"
            systemSearch
            value={list("roles_wanted")}
            onChange={(v) => set({ roles_wanted: v })}
          />
          <ListField
            id="rx"
            label="Ruoli che NON mi interessano"
            type="ruoli"
            systemSearch
            hint="Gli annunci per questi ruoli non verranno mai proposti."
            value={list("roles_excluded")}
            onChange={(v) => set({ roles_excluded: v })}
          />
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Stipendio e luogo</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2 [&>*]:min-w-0">
          <div className="flex flex-wrap gap-2">
            <div className="flex min-w-24 flex-1 flex-col gap-1">
              <Label htmlFor="smin">Minimo €</Label>
              <Input
                id="smin"
                inputMode="numeric"
                value={prefs.salary_min ?? ""}
                onChange={(e) =>
                  set({ salary_min: num(e.target.value, prefs.salary_min) })
                }
              />
            </div>
            <div className="flex min-w-24 flex-1 flex-col gap-1">
              <Label htmlFor="smax">Massimo €</Label>
              <Input
                id="smax"
                inputMode="numeric"
                value={prefs.salary_max ?? ""}
                aria-invalid={!!salaryError}
                aria-describedby={salaryError ? "smax-err" : undefined}
                onChange={(e) =>
                  set({ salary_max: num(e.target.value, prefs.salary_max) })
                }
              />
              {salaryError && (
                <p
                  id="smax-err"
                  role="alert"
                  className="text-xs text-destructive"
                >
                  {salaryError}
                </p>
              )}
            </div>
            <div className="flex flex-col gap-1">
              <Label htmlFor="sunit">Unità</Label>
              <select
                id="sunit"
                className="h-9 rounded-md border bg-background px-2"
                value={prefs.salary_unit ?? "netto_mese"}
                onChange={(e) =>
                  set({
                    salary_unit: e.target.value as Preferences["salary_unit"],
                  })
                }
              >
                <option value="netto_mese">netti / mese</option>
                <option value="ral">lordi / anno (RAL)</option>
              </select>
            </div>
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={prefs.include_no_salary ?? true}
              onChange={(e) => set({ include_no_salary: e.target.checked })}
            />
            Mostra anche annunci senza stipendio indicato
          </label>
          <div className="flex flex-col gap-1">
            <Label htmlFor="zona">Zona (comune)</Label>
            <div className="flex gap-2">
              <div className="flex-1">
                <ZonePicker
                  id="zona"
                  value={prefs.zone}
                  onChange={(zone) => set({ zone })}
                />
              </div>
              {prefs.zone && (
                <Button
                  variant="ghost"
                  onClick={() => set({ zone: null, radius_km: null })}
                >
                  Togli
                </Button>
              )}
            </div>
          </div>
          <div className="flex flex-col gap-1">
            <Label htmlFor="raggio">Raggio</Label>
            <select
              id="raggio"
              className="h-9 rounded-md border bg-background px-2"
              value={prefs.radius_km ?? ""}
              disabled={!prefs.zone}
              title={prefs.zone ? undefined : "Scegli prima una zona"}
              onChange={(e) =>
                set({ radius_km: num(e.target.value, prefs.radius_km) })
              }
            >
              <option value="">Ovunque</option>
              <option value="10">+ 10 km</option>
              <option value="30">+ 30 km</option>
              <option value="50">+ 50 km</option>
            </select>
          </div>
        </CardContent>
      </Card>
      <CommuteSection prefs={prefs} set={set} />
      <Card>
        <CardHeader>
          <CardTitle>Sostegni al reddito</CardTitle>
        </CardHeader>
        <CardContent className="text-sm">
          NASpI e ADI: scadenze, convocazioni e registro delle attività sono
          nella pagina{" "}
          <Link to="/obblighi" className="underline">
            Obblighi
          </Link>
          . Restano solo su questo computer.
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Contratto e orario</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <p className="text-xs text-muted-foreground">
            Nessuna casella selezionata = vanno bene tutti.
          </p>
          <Checks
            legend="Contratto"
            options={CONTRACTS}
            value={prefs.contracts ?? []}
            onChange={(v) => set({ contracts: v })}
          />
          <Checks
            legend="Orario"
            options={SCHEDULES}
            value={prefs.schedules ?? []}
            onChange={(v) => set({ schedules: v })}
          />
        </CardContent>
      </Card>
      <details className="rounded-xl border p-4">
        <summary className="cursor-pointer font-semibold">Altri filtri</summary>
        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 [&>*]:min-w-0">
          <ListField
            id="sw"
            label="Settori preferiti"
            type="settori"
            value={list("sectors_wanted")}
            onChange={(v) => set({ sectors_wanted: v })}
          />
          <ListField
            id="sx"
            label="Settori esclusi"
            type="settori"
            value={list("sectors_excluded")}
            onChange={(v) => set({ sectors_excluded: v })}
          />
          <ListField
            id="cx"
            label="Aziende escluse"
            type={null}
            value={list("companies_excluded")}
            onChange={(v) => set({ companies_excluded: v })}
          />
          <ListField
            id="ax"
            label="Agenzie escluse"
            hint="Scegli dal catalogo o scrivi il nome: gli annunci di queste agenzie vengono scartati."
            type="agenzie"
            value={list("agencies_excluded")}
            onChange={(v) => set({ agencies_excluded: v })}
          />
          <div className="flex flex-col gap-1">
            <Label htmlFor="pub">Pubblicati negli ultimi giorni</Label>
            <PresetInput
              id="pub"
              inputMode="numeric"
              placeholder="giorni"
              value={String(prefs.published_within_days ?? "")}
              presets={[
                { value: "", label: "Qualsiasi" },
                ...[1, 3, 7, 14, 30].map((d) => ({
                  value: String(d),
                  label: d === 1 ? "Ultimo giorno" : `Ultimi ${d} giorni`,
                })),
              ]}
              onChange={(v) =>
                set({
                  published_within_days: num(v, prefs.published_within_days),
                })
              }
            />
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={prefs.exclude_missing_requirements ?? false}
              onChange={(e) =>
                set({ exclude_missing_requirements: e.target.checked })
              }
            />
            Escludi annunci che richiedono patenti o titoli che non ho
          </label>
          <ProtectedCategory profileId={id} />
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={prefs.sfl_attivo ?? false}
              onChange={(e) => set({ sfl_attivo: e.target.checked })}
            />
            Ricevo il Supporto Formazione e Lavoro (promemoria per la conferma
            su SIISL ogni 90 giorni)
          </label>
          {prefs.sfl_attivo && (
            <label className="flex flex-col gap-1 text-sm">
              Data dell'ultima conferma su SIISL
              <input
                type="date"
                className="w-48 rounded-md border px-2 py-1"
                value={prefs.sfl_ultima_conferma ?? ""}
                onChange={(e) =>
                  set({ sfl_ultima_conferma: e.target.value || null })
                }
              />
            </label>
          )}
        </div>
      </details>
    </div>
  )
}
