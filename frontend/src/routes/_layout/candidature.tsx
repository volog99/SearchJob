import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"

import { ApplicationsService } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import useActiveProfile from "@/hooks/useActiveProfile"

export const Route = createFileRoute("/_layout/candidature")({
  component: Candidature,
  head: () => ({ meta: [{ title: "Candidature - SearchJob" }] }),
})

const STATUS: Record<string, string> = {
  inviata: "Inviata",
  serve_intervento: "Serve intervento",
  preparazione: "In preparazione",
  risposta: "Risposta",
  colloquio: "Colloquio",
  offerta: "Offerta",
  rifiutata: "Rifiutata",
  ritirata: "Ritirata",
}

function Candidature() {
  const { active } = useActiveProfile()
  const id = active?.id ?? ""
  const queryClient = useQueryClient()
  const { data } = useQuery({
    queryKey: ["applications", id],
    queryFn: () =>
      ApplicationsService.listApplications({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
  })
  const confirm = useMutation({
    mutationFn: (appId: string) =>
      ApplicationsService.confirm({
        path: { application_id: appId },
        body: { accept_risk: true },
      }),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: ["applications", id] }),
  })
  if (!active) return <p>Crea prima un profilo.</p>
  const blocked = (data ?? []).filter((a) => a.status === "serve_intervento")
  return (
    <div className="flex flex-col gap-5">
      <h1 className="text-2xl font-bold">Candidature</h1>
      {blocked.map((a) => (
        <div
          key={a.id}
          className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-red-50 p-4 text-sm dark:bg-red-950/30"
        >
          <div>
            <b className="text-red-700">Serve il tuo intervento:</b> {a.title} —{" "}
            {a.reason}
          </div>
          {a.reason?.includes("truffa") && (
            <Button variant="outline" onClick={() => confirm.mutate(a.id)}>
              Conferma e invia
            </Button>
          )}
        </div>
      ))}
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
              </tr>
            </thead>
            <tbody>
              {(data ?? []).map((a) => (
                <tr key={a.id} className="border-b">
                  <td className="p-3">
                    <b>{a.title ?? "Annuncio"}</b>
                    <div className="text-muted-foreground">
                      {a.company ?? ""}
                    </div>
                  </td>
                  <td className="p-3 text-muted-foreground">
                    {a.sent_at
                      ? new Date(a.sent_at).toLocaleString("it-IT")
                      : "—"}
                  </td>
                  <td className="p-3">
                    {a.channel === "email" ? "Email" : a.channel}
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
                  </td>
                </tr>
              ))}
              {(data ?? []).length === 0 && (
                <tr>
                  <td
                    colSpan={5}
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
    </div>
  )
}
