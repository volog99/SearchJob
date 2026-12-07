import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useState } from "react"
import { toast } from "sonner"

import { CompaniesService, type CompanyOut, ProfileDataService } from "@/client"
import DisabledHint from "@/components/Common/DisabledHint"
import { prepareHint } from "@/components/Common/disabledReasons"
import { PageError } from "@/components/Common/PageState"
import PresetInput from "@/components/Common/PresetInput"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import useCustomToast from "@/hooks/useCustomToast"
import { plural } from "@/lib/italian"
import { K, profileKey } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import { foundBy, matchesCompany, preparedSummary } from "./companyText"

/** Scheda «Trova»: aziende del settore nel raggio, escluse quelle da non contattare. */
export default function FindTab({
  profileId,
  mode,
  onPrepared,
  filter = "",
}: {
  profileId: string
  /** Filtro «per nome o comune» dell'intestazione: nasconde solo righe, non cambia i dati. */
  filter?: string
  mode: "B" | "C"
  onPrepared: (tab: "invio" | "mano") => void
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [form, setForm] = useState({
    sector: "",
    comune: "",
    radius: "",
    elenco: "",
  })
  const [chosen, setChosen] = useState<Set<string>>(new Set())
  const [info, setInfo] = useState<{
    warnings: string[]
    attribution: string
  }>()
  // comune proposto dalla zona delle Preferenze, modificabile
  const prefs = useQuery({
    queryKey: profileKey(profileId, "preferences"),
    queryFn: () =>
      ProfileDataService.dataGetPreferences({
        path: { profile_id: profileId },
      }).then((r) => r.data),
  })
  useEffect(() => {
    const zone = (prefs.data as { zone?: string } | undefined)?.zone
    if (zone) setForm((f) => (f.comune ? f : { ...f, comune: zone }))
  }, [prefs.data])
  const sectors = useQuery({
    queryKey: [K.sectors],
    queryFn: () => CompaniesService.listSectors().then((r) => r.data),
  })
  const companies = useQuery({
    queryKey: [K.companies, profileId],
    queryFn: () =>
      CompaniesService.listCompanies({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const find = useMutation({
    mutationFn: () =>
      CompaniesService.find({
        path: { profile_id: profileId },
        body: {
          sector: form.sector || null,
          comune: form.comune || null,
          radius_km: form.radius ? Number(form.radius) : null,
          elenco: form.elenco || null,
        },
      }).then((r) => r.data),
    onSuccess: (data) => {
      setInfo({ warnings: data.warnings, attribution: data.attribution })
      queryClient.invalidateQueries({ queryKey: [K.companies, profileId] })
    },
    onError: handleError.bind(showErrorToast),
  })
  const prepare = useMutation({
    mutationFn: () =>
      CompaniesService.prepareOutreach({
        path: { profile_id: profileId },
        body: { company_ids: [...chosen], mode },
      }),
    onSuccess: (r) => {
      // il messaggio nasce da ciò che il server ha fatto davvero (regola errori.md)
      const done = preparedSummary(r.data ?? [])
      if (done.kind === "success") showSuccessToast(done.text)
      else if (done.kind === "warning") toast.warning(done.text)
      else showErrorToast(done.text)
      setChosen(new Set())
      queryClient.invalidateQueries({ queryKey: [K.outreach, profileId] })
      if (done.tab) onPrepared(done.tab)
    },
    onError: handleError.bind(showErrorToast),
  })
  const shown = (companies.data ?? []).filter((c) => matchesCompany(c, filter))
  const row = (c: CompanyOut) => {
    const id = c.company.id ?? ""
    return (
      <tr
        key={id}
        className="border-t max-md:flex max-md:flex-wrap max-md:items-center max-md:gap-x-2 max-md:py-2"
      >
        <td className="p-0">
          <label className="flex cursor-pointer items-center justify-center p-1 touch:p-3">
            <input
              type="checkbox"
              className="size-4"
              aria-label={`Seleziona ${c.company.name || c.company.domain}`}
              disabled={Boolean(c.excluded)}
              checked={chosen.has(id)}
              onChange={(e) => {
                const next = new Set(chosen)
                e.target.checked ? next.add(id) : next.delete(id)
                setChosen(next)
              }}
            />
          </label>
        </td>
        <td className="p-1 font-medium">
          {c.company.name || "Azienda da Google Maps"}
          {c.company.domain && (
            <div className="text-muted-foreground">{c.company.domain}</div>
          )}
        </td>
        <td className="p-1">{c.company.municipality ?? ""}</td>
        <td className="p-1">{foundBy(c.company.found_by ?? [])}</td>
        <td className="p-1 tabular-nums">{c.score ?? "n.d."}</td>
        <td className="p-1">
          {c.excluded ? (
            <span className="text-muted-foreground">{c.excluded}</span>
          ) : (
            plural(c.contacts.length, "contatto", "contatti")
          )}
        </td>
      </tr>
    )
  }
  const field = (key: keyof typeof form, label: string) => (
    <label htmlFor={`az-${key}`} className="flex flex-col gap-1 text-sm">
      {label}
      <Input
        id={`az-${key}`}
        value={form[key]}
        onChange={(e) => setForm({ ...form, [key]: e.target.value })}
      />
    </label>
  )
  return (
    <div className="flex flex-col gap-3">
      <div className="grid gap-2 sm:grid-cols-4">
        <label className="flex flex-col gap-1 text-sm">
          Settore
          <select
            aria-label="Settore"
            className="rounded-md border px-2 py-1.5"
            value={form.sector}
            onChange={(e) => setForm({ ...form, sector: e.target.value })}
          >
            <option value="">Dai miei ruoli</option>
            {(sectors.data ?? []).map((s) => (
              <option key={s.key} value={s.key}>
                {s.nome}
              </option>
            ))}
          </select>
        </label>
        {field("comune", "Comune")}
        <div className="flex flex-col gap-1 text-sm">
          <label htmlFor="az-radius">Raggio</label>
          <PresetInput
            id="az-radius"
            inputMode="numeric"
            placeholder="km"
            value={form.radius}
            onChange={(v) => setForm({ ...form, radius: v })}
            presets={[
              { value: "", label: "Dalle Preferenze" },
              ...[10, 30, 50].map((k) => ({
                value: String(k),
                label: `${k} km`,
              })),
            ]}
          />
        </div>
      </div>
      <label className="flex flex-col gap-1 text-sm">
        Oppure incolla un elenco (una azienda per riga, anche con il sito)
        <textarea
          className="min-h-12 rounded-md border px-2 py-1"
          value={form.elenco}
          onChange={(e) => setForm({ ...form, elenco: e.target.value })}
        />
      </label>
      <Button
        className="self-start"
        onClick={() => find.mutate()}
        disabled={find.isPending}
      >
        {find.isPending ? "Cerco le aziende…" : "Trova aziende"}
      </Button>
      {info?.warnings.map((w) => (
        <p key={w} className="text-sm text-warning">
          {w}
        </p>
      ))}
      {companies.isError && (
        <PageError
          what="le aziende salvate"
          error={companies.error}
          onRetry={companies.refetch}
        />
      )}
      {(companies.data ?? []).length > 0 && (
        <>
          <div className="overflow-x-auto">
            <table className="w-full text-sm" data-testid="aziende-trovate">
              {/* stesso stile delle altre tabelle (G22); sotto md righe a blocchi (G4) */}
              <thead className="max-md:hidden">
                <tr className="border-b text-left text-[12px] font-medium tracking-wide text-muted-foreground uppercase">
                  <th className="p-1" />
                  <th className="p-1">Azienda</th>
                  <th className="p-1">Comune</th>
                  <th className="p-1">Fonti</th>
                  <th className="p-1">Voto</th>
                  <th className="p-1">Stato</th>
                </tr>
              </thead>
              <tbody className="max-md:block">
                {shown.map(row)}
              </tbody>
            </table>
            {shown.length === 0 && (
              <p className="text-muted-foreground p-3 text-sm">
                Nessuna azienda con «{filter.trim()}»: prova con meno lettere.
              </p>
            )}
          </div>
          <Button
            className="self-start"
            disabled={chosen.size === 0 || prepare.isPending}
            aria-describedby={
              prepareHint(chosen.size) ? "prepara-hint" : undefined
            }
            onClick={() => prepare.mutate()}
          >
            Prepara selezionate
          </Button>
          <DisabledHint id="prepara-hint" reason={prepareHint(chosen.size)} />
          <p className="text-xs text-muted-foreground">
            {info?.attribution || "© OpenStreetMap contributors"}
          </p>
        </>
      )}
    </div>
  )
}
