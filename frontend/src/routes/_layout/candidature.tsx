import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute, Link, useNavigate } from "@tanstack/react-router"
import { Fragment, useState } from "react"
import { ApplicationsService } from "@/client"
import ApplicationDetail, {
  STATUS,
} from "@/components/Applications/ApplicationDetail"
import ApplicationsTabs from "@/components/Applications/ApplicationsTabs"
import Board from "@/components/Applications/Board"
import InterventionBanner from "@/components/Applications/InterventionBanner"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import useActiveProfile from "@/hooks/useActiveProfile"
import { formatDateTime } from "@/lib/dates"

export const Route = createFileRoute("/_layout/candidature")({
  component: Candidature,
  validateSearch: (s: Record<string, unknown>): { app?: string } => ({
    app: typeof s.app === "string" ? s.app : undefined,
  }),
  head: () => ({ meta: [{ title: "Candidature - SearchJob" }] }),
})

const VIEW_KEY = "searchjob.candidature.vista"

/** Vista ricordata nel browser; senza archivio (modalità privata, blocco) si apre l'Elenco. */
function readView(): "elenco" | "bacheca" {
  try {
    return localStorage.getItem(VIEW_KEY) === "bacheca" ? "bacheca" : "elenco"
  } catch {
    return "elenco"
  }
}

function Candidature() {
  const [view, setViewState] = useState(readView)
  const setView = (v: "elenco" | "bacheca") => {
    setViewState(v)
    try {
      localStorage.setItem(VIEW_KEY, v)
    } catch {
      // archivio non disponibile: la scelta vale solo per questa visita
    }
  }
  const { active, isLoading, isError } = useActiveProfile()
  const id = active?.id ?? ""
  const { data } = useQuery({
    queryKey: ["applications", id],
    queryFn: () =>
      ApplicationsService.listApplications({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
  })
  const queryClient = useQueryClient()
  // Il dettaglio aperto sta nell'URL (?app=…): «Indietro» del browser lo chiude,
  // e un clic su una notifica apre quella candidatura.
  const { app: open } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const setOpen = (app: string | null) =>
    navigate({ search: (s) => ({ ...s, app: app ?? undefined }) })
  const confirm = useMutation({
    mutationFn: (appId: string) =>
      ApplicationsService.confirm({
        path: { application_id: appId },
        body: {},
      }),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: ["applications", id] }),
  })
  if (isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        error={isError}
        what="Qui segui le candidature inviate: stato, risposte e prossimi passi."
      />
    )
  const blocked = (data ?? []).filter((a) => a.status === "serve_intervento")
  const offers = (data ?? []).filter((a) => a.status === "offerta")
  return (
    <div className="flex flex-col gap-5">
      <ApplicationsTabs />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Candidature</h1>
        <fieldset className="flex">
          <legend className="sr-only">Vista</legend>
          {(["elenco", "bacheca"] as const).map((v) => (
            <Button
              key={v}
              size="sm"
              variant={view === v ? "default" : "outline"}
              aria-pressed={view === v}
              onClick={() => setView(v)}
            >
              {v === "elenco" ? "Elenco" : "Bacheca"}
            </Button>
          ))}
        </fieldset>
        {offers.length > 0 && (
          <Button asChild variant="outline">
            <Link
              to="/offerte"
              search={{
                ids: offers
                  .slice(0, 4)
                  .map((a) => a.id)
                  .join(","),
              }}
            >
              {offers.length > 1
                ? `Confronta offerte (${Math.min(offers.length, 4)})`
                : "Vedi l'offerta"}
            </Link>
          </Button>
        )}
      </div>
      {blocked.map((a) => (
        <InterventionBanner key={a.id} app={a} profileId={id} />
      ))}
      {view === "bacheca" && (
        <>
          <Board profileId={id} apps={data ?? []} onOpen={(a) => setOpen(a)} />
          {(data ?? [])
            .filter((a) => a.id === open)
            .map((a) => (
              <ApplicationDetail key={a.id} app={a} profileId={id} />
            ))}
        </>
      )}
      {view === "elenco" && (
        <Card>
          <CardContent className="overflow-x-auto p-0">
            <table className="w-full min-w-[640px] text-sm">
              <thead>
                <tr className="border-b text-left text-xs text-muted-foreground">
                  <th className="p-3">Annuncio</th>
                  <th className="p-3">Inviata il</th>
                  <th className="p-3">Come</th>
                  <th className="p-3">Allegati</th>
                  <th className="p-3">Stato</th>
                  <th className="p-3" />
                </tr>
              </thead>
              <tbody>
                {(data ?? []).map((a) => (
                  <Fragment key={a.id}>
                    <tr className="border-b">
                      <td className="p-3">
                        <b>{a.title ?? "Annuncio"}</b>
                        <div className="text-muted-foreground">
                          {a.company ?? ""}
                          {a.kind === "spontaneous" && (
                            <span className="ml-2 rounded-full bg-spont-soft px-2 py-0.5 text-xs text-spont">
                              Spontanea
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="p-3 text-muted-foreground">
                        {a.sent_at ? formatDateTime(a.sent_at) : "—"}
                      </td>
                      <td className="p-3">
                        {a.channel === "email"
                          ? "Email"
                          : a.channel === "form"
                            ? "Modulo"
                            : a.channel}
                      </td>
                      <td className="p-3 text-muted-foreground">
                        {a.attachments.join(", ") || "—"}
                      </td>
                      <td className="p-3">
                        <Badge
                          variant={
                            a.status === "serve_intervento"
                              ? "destructive"
                              : "secondary"
                          }
                        >
                          {STATUS[a.status] ?? a.status}
                        </Badge>
                        {a.status === "pronta" && (
                          <Button
                            size="sm"
                            className="ml-2"
                            onClick={() => confirm.mutate(a.id)}
                            disabled={confirm.isPending}
                          >
                            Conferma invio
                          </Button>
                        )}
                      </td>
                      <td className="p-3">
                        <Button
                          variant="ghost"
                          size="sm"
                          aria-label={`Dettagli ${a.title ?? "annuncio"}`}
                          onClick={() => setOpen(open === a.id ? null : a.id)}
                        >
                          {open === a.id ? "Chiudi" : "Dettagli"}
                        </Button>
                      </td>
                    </tr>
                    {open === a.id && (
                      <tr>
                        <td colSpan={6}>
                          <ApplicationDetail app={a} profileId={id} />
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
                {(data ?? []).length === 0 && (
                  <tr>
                    <td
                      colSpan={6}
                      className="p-6 text-center text-muted-foreground"
                    >
                      Nessuna candidatura ancora.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
