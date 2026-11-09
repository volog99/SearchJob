import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"

import { type Source, SourcesService } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useAuth from "@/hooks/useAuth"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"
import FoundSites from "../Sources/FoundSites"

const KINDS: Record<string, string> = {
  email_alert: "Avvisi email (LinkedIn, Indeed, InfoJobs…)",
  manual: "Annunci aggiunti a mano",
  jsonld: "Pagina web",
  ats: "Sito di selezione",
  adzuna: "Adzuna",
  jooble: "Jooble",
  recipe_page: "Sito letto con la ricetta",
  public_endpoint: "Endpoint pubblico",
  api: "API ufficiale",
  portale: "Portale (solo avviso email)",
  sito: "Sito trovato",
  inpa: "Concorsi pubblici (inPA)",
  jobspy: "JobSpy (Indeed Italia)",
  gu_concorsi: "Gazzetta Ufficiale, 4ª serie",
  agency: "Agenzie per il lavoro",
}
const STATES: Record<string, string> = {
  da_aggiornare: "Da aggiornare",
  da_configurare: "Da configurare",
  in_attesa_chiave: "In attesa di chiave",
  solo_email: "Solo avviso email",
}

const KEY_KINDS = new Set(["adzuna", "jooble"])

/** Dove si completa una fonte «da configurare»: chiavi API o account email. */
function SetupHint({ kind, admin }: { kind: string; admin: boolean }) {
  if (kind === "email_alert")
    return (
      <Link
        to="/settings/$section"
        params={{ section: "candidature" }}
        className="underline"
      >
        Vai a Impostazioni → Candidature
      </Link>
    )
  if (!KEY_KINDS.has(kind)) return null
  if (!admin)
    return (
      <span className="text-muted-foreground">
        La chiave la inserisce l'amministratore
      </span>
    )
  return (
    <Button size="sm" variant="outline" asChild>
      <Link
        to="/settings/$section"
        params={{ section: "chiavi" }}
        search={{ servizio: kind }}
      >
        Inserisci la chiave
      </Link>
    </Button>
  )
}

export default function SourcesPanel({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const sources = useQuery({
    queryKey: ["sources", profileId],
    queryFn: () =>
      SourcesService.listSources({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: ["sources", profileId] })
  const toggle = useMutation({
    mutationFn: ({ id, on }: { id: string; on: boolean }) =>
      SourcesService.setSourceStatus({
        path: { source_id: id },
        body: { status: on ? "attiva" : "disattiva" },
      }),
    onError: handleError.bind(showErrorToast),
    onSettled: refresh,
  })
  const fallback = useMutation({
    mutationFn: (id: string) =>
      SourcesService.confirmFallback({
        path: { source_id: id },
        body: { confirmed: true },
      }),
    onSuccess: () =>
      showSuccessToast("Lettura con l'AI confermata fino alla nuova ricetta"),
    onError: handleError.bind(showErrorToast),
    onSettled: refresh,
  })
  const row = (s: Source) => {
    const name = s.name || KINDS[s.kind] || s.kind
    return (
      <li key={s.id} className="flex flex-wrap items-center gap-2 py-1">
        {s.status === "proposta" ? (
          <Button
            size="sm"
            aria-label={`Attiva ${name}`}
            onClick={() => toggle.mutate({ id: s.id ?? "", on: true })}
          >
            Attiva
          </Button>
        ) : (
          <input
            type="checkbox"
            aria-label={name}
            className="size-4"
            checked={s.status !== "disattiva"}
            disabled={s.kind === "manual"}
            onChange={(e) =>
              toggle.mutate({ id: s.id ?? "", on: e.target.checked })
            }
          />
        )}
        <span className="font-medium">{name}</span>
        <span className="text-muted-foreground">{KINDS[s.kind] ?? s.kind}</span>
        {s.status === "proposta" && (
          <Badge variant="secondary">Proposta nuova</Badge>
        )}
        {STATES[s.status ?? ""] && (
          <Badge variant="outline">{STATES[s.status ?? ""]}</Badge>
        )}
        {(s.status === "errore" || s.status === "da_aggiornare") &&
          s.last_error && (
            <span className="w-full text-amber-700">△ {s.last_error}</span>
          )}
        {s.status === "da_configurare" && (
          <span
            className="flex w-full flex-wrap items-center gap-2 text-muted-foreground"
            data-testid="fonte-da-configurare"
          >
            {s.last_error}
            <SetupHint kind={s.kind} admin={!!user?.is_superuser} />
          </span>
        )}
        {s.status === "da_aggiornare" && !s.config?.ripiego_confermato && (
          <Button
            size="sm"
            variant="outline"
            onClick={() => fallback.mutate(s.id ?? "")}
          >
            Leggi con l'AI finché non è aggiornata
          </Button>
        )}
        {typeof s.config?.guida === "string" && s.status !== "proposta" && (
          <span className="w-full text-muted-foreground">{s.config.guida}</span>
        )}
        {typeof s.config?.nota === "string" && s.config.nota && (
          <span className="w-full text-muted-foreground">{s.config.nota}</span>
        )}
      </li>
    )
  }
  return (
    <Card>
      <CardHeader>
        <CardTitle>Fonti</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <FoundSites profileId={profileId} />
        <ul className="text-sm">
          {(sources.data ?? []).filter((s) => s.kind !== "sito").map(row)}
        </ul>
      </CardContent>
    </Card>
  )
}
