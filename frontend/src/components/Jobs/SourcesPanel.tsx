import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { type Source, SourcesService } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useAuth from "@/hooks/useAuth"
import useCustomToast from "@/hooks/useCustomToast"
import { waitTask } from "@/lib/waitTask"
import { handleError } from "@/utils"

const KINDS: Record<string, string> = {
  email_alert: "Avvisi email (LinkedIn, Indeed, InfoJobs…)",
  manual: "Annunci aggiunti a mano",
  jsonld: "Pagina web",
  ats: "Sito di selezione",
  adzuna: "Adzuna",
  jooble: "Jooble",
}

function KeysForm() {
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [keys, setKeys] = useState({ id: "", key: "", jooble: "", tavily: "" })
  const status = useQuery({
    queryKey: ["source-keys"],
    queryFn: () => SourcesService.getSourceKeys().then((r) => r.data),
  })
  const save = useMutation({
    mutationFn: () =>
      SourcesService.putSourceKeys({
        body: {
          adzuna_app_id: keys.id || null,
          adzuna_app_key: keys.key || null,
          jooble_key: keys.jooble || null,
          tavily_key: keys.tavily || null,
        },
      }),
    onSuccess: () => {
      showSuccessToast("Chiavi salvate")
      setKeys({ id: "", key: "", jooble: "", tavily: "" })
      status.refetch()
    },
    onError: handleError.bind(showErrorToast),
  })
  const field = (k: keyof typeof keys, label: string, done?: boolean) => (
    <div className="flex flex-col gap-1">
      <Label htmlFor={`key-${k}`}>
        {label} {done ? "✓" : ""}
      </Label>
      <Input
        id={`key-${k}`}
        type="password"
        value={keys[k]}
        onChange={(e) => setKeys({ ...keys, [k]: e.target.value })}
      />
    </div>
  )
  return (
    <details className="text-sm">
      <summary className="cursor-pointer text-muted-foreground">
        Chiavi API delle fonti (facoltative, gratuite)
      </summary>
      <form
        className="mt-3 grid gap-3 sm:grid-cols-2"
        onSubmit={(e) => {
          e.preventDefault()
          save.mutate()
        }}
      >
        {field("id", "Adzuna app_id", status.data?.adzuna)}
        {field("key", "Adzuna app_key")}
        {field("jooble", "Jooble", status.data?.jooble)}
        {field(
          "tavily",
          "Tavily (ricerca web, facoltativa)",
          status.data?.tavily,
        )}
        <Button type="submit" variant="outline" className="self-start">
          Salva chiavi
        </Button>
      </form>
    </details>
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
  const discover = useMutation({
    mutationFn: async () => {
      const res = await SourcesService.discoverSources({
        path: { profile_id: profileId },
      })
      await waitTask(res.data.id ?? "", {
        tries: 400,
        label: "La ricerca delle fonti",
      })
    },
    onSuccess: () => showSuccessToast("Ricerca delle fonti completata"),
    onError: (e: Error) => showErrorToast(e.message),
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
        {s.status === "errore" && s.last_error && (
          <span className="w-full text-amber-700">△ {s.last_error}</span>
        )}
        {typeof s.config?.nota === "string" && s.config.nota && (
          <span className="w-full text-muted-foreground">{s.config.nota}</span>
        )}
      </li>
    )
  }
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between gap-3">
        <CardTitle>Fonti</CardTitle>
        <Button
          variant="outline"
          onClick={() => discover.mutate()}
          disabled={discover.isPending}
        >
          {discover.isPending ? "Cerco nuove fonti…" : "Trova nuove fonti"}
        </Button>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <ul className="text-sm">{(sources.data ?? []).map(row)}</ul>
        {user?.is_superuser && <KeysForm />}
      </CardContent>
    </Card>
  )
}
