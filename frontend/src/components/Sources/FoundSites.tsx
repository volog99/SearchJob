import { useMutation, useQueryClient } from "@tanstack/react-query"
import { AxiosError } from "axios"
import { useState } from "react"

import {
  type ActivationOut,
  type FindOut,
  type SiteOut,
  SourcesService,
} from "@/client"
import Technical from "@/components/Common/Technical"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"
import ReviewsDialog from "./ReviewsDialog"

const KIND: Record<string, string> = {
  api_ufficiale: "API ufficiale",
  endpoint_pubblico: "Endpoint pubblico",
  jsonld_ats: "JSON-LD / ATS",
  layout: "Layout da imparare",
  solo_email: "Solo avviso email",
}
const STATUS: Record<string, string> = {
  attiva: "Attivata",
  proposta:
    "Ricetta pronta: controlla l'anteprima e attivala nell'elenco Fonti",
  in_attesa_chiave: "In attesa di chiave",
  solo_email: "Solo avviso email",
  conferma_costo: "Serve la conferma del costo",
  non_leggibile: "Non leggibile",
  non_trovata: "Non trovata",
}
type SortKey = "score" | "pertinence"

export default function FoundSites({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const [found, setFound] = useState<FindOut>()
  const [sort, setSort] = useState<SortKey>("pertinence")
  const [chosen, setChosen] = useState<Set<string>>(new Set())
  const [results, setResults] = useState<ActivationOut[]>([])
  const [reviewWarning, setReviewWarning] = useState<string>()
  const path = { profile_id: profileId }

  const find = useMutation({
    mutationFn: () => SourcesService.find({ path }).then((r) => r.data),
    onSuccess: (data) => {
      setFound(data)
      setChosen(new Set())
      setResults([])
    },
    onError: handleError.bind(showErrorToast),
  })
  const reviews = useMutation({
    mutationFn: (confirmed: boolean) =>
      SourcesService.reviews({
        path,
        body: { domains: (found?.sites ?? []).map((s) => s.domain), confirmed },
      }).then((r) => r.data),
    onSuccess: (data) => {
      setReviewWarning(undefined)
      const byDomain = new Map(data.map((r) => [r.domain, r]))
      setFound(
        (f) =>
          f && {
            ...f,
            sites: f.sites.map((s) => {
              const r = byDomain.get(s.domain)
              return r ? { ...s, score: r.score, summary: r.summary } : s
            }),
          },
      )
    },
    onError: (err: Error) => {
      if (err instanceof AxiosError && err.response?.status === 409) {
        setReviewWarning(String(err.response.data?.detail ?? ""))
        return
      }
      handleError.bind(showErrorToast)(err)
    },
  })
  const activate = useMutation({
    mutationFn: ({
      items,
      confirmed,
    }: {
      items: SiteOut[]
      confirmed: boolean
    }) =>
      SourcesService.activateSelected({
        path,
        body: {
          items: items.map((s) => ({
            domain: s.domain,
            kind: s.kind as ActivationItemKind,
          })),
          confirmed,
        },
      }).then((r) => r.data),
    onSuccess: (data) => {
      setResults(data)
      queryClient.invalidateQueries({ queryKey: ["sources", profileId] })
    },
    onError: handleError.bind(showErrorToast),
  })

  const sites = [...(found?.sites ?? [])].sort(
    (a, b) => (b[sort] ?? -1) - (a[sort] ?? -1),
  )
  const selected = sites.filter((s) => chosen.has(s.domain))
  const toConfirm = results.filter((r) => r.status === "conferma_costo")
  const header = (key: SortKey, label: string) => (
    <th className="p-1 text-left">
      <button
        type="button"
        className="underline"
        aria-label={`Ordina per ${label.toLowerCase()}`}
        onClick={() => setSort(key)}
      >
        {label} {sort === key ? "↓" : ""}
      </button>
    </th>
  )

  return (
    <div className="flex flex-col gap-3 text-sm">
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => find.mutate()} disabled={find.isPending}>
          {find.isPending ? "Cerco e classifico i siti…" : "Trova fonti"}
        </Button>
        {found && found.sites.length > 0 && (
          <Button
            variant="outline"
            onClick={() => reviews.mutate(false)}
            disabled={reviews.isPending}
          >
            Valuta recensioni
            <Technical> (circa {found.review_cost_estimate} token)</Technical>
          </Button>
        )}
      </div>
      {reviewWarning && (
        <p
          className="flex flex-wrap items-center gap-2"
          data-testid="conferma-recensioni"
        >
          {reviewWarning}
          <Button size="sm" onClick={() => reviews.mutate(true)}>
            Confermo
          </Button>
        </p>
      )}
      {found && found.sites.length === 0 && (
        <p className="text-muted-foreground">Nessun sito trovato.</p>
      )}
      {sites.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full tabular-nums" data-testid="siti-trovati">
            <thead>
              <tr>
                <th className="p-1 text-left">Nome</th>
                <th className="p-1 text-left">Tipo di lettura</th>
                {header("score", "Voto")}
                {header("pertinence", "Pertinenza")}
                <th className="p-1 text-left">Giudizio</th>
                <th className="p-1 text-left">Costo</th>
                <th className="p-1" />
              </tr>
            </thead>
            <tbody>
              {sites.map((s) => (
                <tr key={s.domain} className="border-t">
                  <td className="p-1">
                    <div className="font-medium">{s.domain}</div>
                    <div className="text-muted-foreground">{s.name}</div>
                  </td>
                  <td className="p-1">{KIND[s.kind] ?? s.kind}</td>
                  <td className="p-1">
                    {s.score ?? "n.d."} <ReviewsDialog domain={s.domain} />
                  </td>
                  <td className="p-1">{s.pertinence ?? "n.d."}</td>
                  <td className="p-1">{s.summary || s.reason}</td>
                  <td className="p-1">{s.cost ? `${s.cost} token` : "0"}</td>
                  <td className="p-1">
                    <input
                      type="checkbox"
                      className="size-4"
                      aria-label={`Seleziona ${s.domain}`}
                      checked={chosen.has(s.domain)}
                      onChange={(e) => {
                        const next = new Set(chosen)
                        e.target.checked
                          ? next.add(s.domain)
                          : next.delete(s.domain)
                        setChosen(next)
                      }}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <Button
            className="mt-2"
            disabled={selected.length === 0 || activate.isPending}
            onClick={() =>
              activate.mutate({ items: selected, confirmed: false })
            }
          >
            Attiva selezionati
          </Button>
        </div>
      )}
      {results.length > 0 && (
        <ul className="flex flex-col gap-1" data-testid="esito-attivazione">
          {results.map((r) => (
            <li key={r.domain}>
              <span className="font-medium">{r.domain}</span>:{" "}
              {STATUS[r.status] ?? r.status}
              {r.estimate ? (
                <Technical>{` (circa ${r.estimate} token)`}</Technical>
              ) : (
                ""
              )}
              {r.guide && (
                <div className="text-muted-foreground">{r.guide}</div>
              )}
              {(r.preview ?? []).length > 0 && (
                <ul className="ml-4 list-disc">
                  {(r.preview ?? []).map((p, i) => (
                    <li key={i}>
                      {String(p.title ?? "")}
                      {p.email
                        ? ` · ${String(p.email).replace("mailto:", "")}`
                        : ""}
                    </li>
                  ))}
                </ul>
              )}
              {!r.guide && r.status !== "attiva" && r.reason && (
                <div className="text-muted-foreground">{r.reason}</div>
              )}
            </li>
          ))}
          {toConfirm.length > 0 && (
            <Button
              size="sm"
              className="self-start"
              onClick={() =>
                activate.mutate({
                  items: sites.filter((s) =>
                    toConfirm.some((r) => r.domain === s.domain),
                  ),
                  confirmed: true,
                })
              }
            >
              Confermo il costo e imparo i siti
            </Button>
          )}
        </ul>
      )}
    </div>
  )
}

type ActivationItemKind =
  | "api_ufficiale"
  | "endpoint_pubblico"
  | "jsonld_ats"
  | "layout"
  | "solo_email"
