// «Dal tuo elenco» (spec estrazione locale §3): i siti di `catalog/user_sites.yaml` con l'esito della verifica.
// Niente si attiva da solo: si scelgono e si attivano con «Attiva selezionati» (rotte «Aggiungi a mano» e «Attiva»).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { type ActivateItem, SourcesService, type UserSiteOut } from "@/client"
import EmptyState from "@/components/Common/EmptyState"
import Technical from "@/components/Common/Technical"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Switch } from "@/components/ui/switch"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDate } from "@/lib/dates"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import SourceStatusBadge from "./SourceStatusBadge"
import {
  type ActivationSummary,
  activateSites,
  selectable,
  siteNote,
  siteTechnical,
} from "./userSites"

const ALL = ""

function Summary({ result }: { result: ActivationSummary }) {
  const line = (label: string, names: string[], tone = "") =>
    names.length > 0 && (
      <span className={`block ${tone}`}>
        {label}: {names.join(" · ")}
      </span>
    )
  return (
    <p role="status" className="text-sm" data-testid="esito-elenco">
      {line("Attivati", result.active)}
      {line(
        "Da imparare (li trovi tra le proposte: l'AI chiede prima il costo)",
        result.toLearn,
      )}
      {line("Da completare", result.toFinish)}
      {line("Non riusciti", result.failed, "text-warning")}
    </p>
  )
}

export default function UserSitesCard({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const [open, setOpen] = useState(false)
  const [category, setCategory] = useState(ALL)
  const [onlyNew, setOnlyNew] = useState(true)
  const [picked, setPicked] = useState<Set<string>>(new Set())
  const [step, setStep] = useState(0)
  const [result, setResult] = useState<ActivationSummary | null>(null)
  const list = useQuery({
    queryKey: [K.sources, profileId, "user-sites"],
    queryFn: () =>
      SourcesService.listUserSites({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    enabled: open && Boolean(profileId),
  })
  const sites = list.data ?? []
  const shown = sites.filter(
    (s) =>
      (category === ALL || s.category === category) &&
      (!onlyNew || selectable(s)),
  )
  const chosen = sites.filter((s) => picked.has(s.id) && selectable(s))
  const activate = useMutation({
    mutationFn: (targets: UserSiteOut[]) =>
      activateSites(
        targets,
        {
          addByHand: (url) =>
            SourcesService.addByHand({
              path: { profile_id: profileId },
              body: { url },
            }).then((r) => r.data),
          activate: (domain, kind, adapter) =>
            SourcesService.activateSelected({
              path: { profile_id: profileId },
              body: {
                items: [
                  { domain, kind: kind as ActivateItem["kind"], adapter },
                ],
                confirmed: false,
              },
            }).then((r) => r.data[0] ?? { status: "non_trovata" }),
        },
        setStep,
      ),
    onSuccess: (done) => {
      setResult(done)
      setPicked(new Set())
    },
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.sources, profileId] }),
  })
  const toggle = (id: string, on: boolean) =>
    setPicked((prev) => {
      const next = new Set(prev)
      if (on) next.add(id)
      else next.delete(id)
      return next
    })
  const categories = [...new Set(sites.map((s) => s.category))].filter(Boolean)
  return (
    <Card data-testid="dal-tuo-elenco">
      <CardHeader>
        <CardTitle>Dal tuo elenco</CardTitle>
        <p className="text-sm text-muted-foreground">
          I siti del tuo elenco, già verificati. Niente si attiva da solo:
          scegli quelli che vuoi e premi «Attiva selezionati».
        </p>
      </CardHeader>
      <CardContent className="flex flex-col gap-3 text-sm">
        {!open ? (
          <Button
            variant="outline"
            className="self-start"
            aria-expanded={false}
            onClick={() => setOpen(true)}
          >
            Mostra il tuo elenco
          </Button>
        ) : list.isPending ? (
          <p className="text-muted-foreground">Carico l'elenco…</p>
        ) : list.isError ? (
          <p role="alert" className="text-destructive">
            {errorText(list.error)}
          </p>
        ) : sites.length === 0 ? (
          <EmptyState
            title="Il tuo elenco è vuoto."
            description="Puoi sempre aggiungere un sito a mano qui sopra."
          />
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-4">
              <label className="flex items-center gap-2">
                Categoria
                <select
                  className="h-9 rounded-md border bg-surface-2 px-2"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                >
                  <option value={ALL}>Tutte</option>
                  {categories.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </label>
              <span className="flex items-center gap-2">
                <Switch
                  id="elenco-solo-nuovi"
                  checked={onlyNew}
                  onCheckedChange={setOnlyNew}
                />
                <label htmlFor="elenco-solo-nuovi">
                  Solo quelli da attivare
                </label>
              </span>
            </div>
            {shown.length === 0 ? (
              <p className="text-muted-foreground">
                Nessun sito con questi filtri.
              </p>
            ) : (
              <ul className="flex flex-col" data-testid="elenco-siti">
                {shown.map((s) => (
                  <li
                    key={s.id}
                    className="flex items-start gap-3 border-t border-row-divider py-2"
                  >
                    <Checkbox
                      className="mt-1"
                      aria-label={`Seleziona ${s.name}`}
                      checked={picked.has(s.id)}
                      disabled={!selectable(s) || activate.isPending}
                      onCheckedChange={(on) => toggle(s.id, on === true)}
                    />
                    <span className="min-w-0 flex-1">
                      <span className="flex flex-wrap items-center gap-2">
                        <span className="font-medium">{s.name}</span>
                        {s.address && (
                          <span className="font-mono text-[12px] text-foreground-secondary">
                            {s.address}
                          </span>
                        )}
                        {s.source_status && (
                          <SourceStatusBadge status={s.source_status} />
                        )}
                      </span>
                      <span className="block text-[13px] text-muted-foreground">
                        {siteNote(s)}
                        {s.checked_on &&
                          ` · verificato il ${formatDate(s.checked_on)}`}
                        <Technical> · {siteTechnical(s)}</Technical>
                      </span>
                    </span>
                  </li>
                ))}
              </ul>
            )}
            <Button
              className="self-start"
              disabled={chosen.length === 0 || activate.isPending}
              onClick={() => {
                setResult(null)
                activate.mutate(chosen)
              }}
            >
              {activate.isPending
                ? `Attivo ${Math.min(step + 1, chosen.length)} di ${chosen.length}…`
                : `Attiva selezionati (${chosen.length})`}
            </Button>
            {result && <Summary result={result} />}
          </>
        )}
      </CardContent>
    </Card>
  )
}
