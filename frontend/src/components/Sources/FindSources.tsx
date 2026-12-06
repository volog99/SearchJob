// «Cerca nuove fonti» (gratis, senza AI) con la barra, e «Aggiungi a mano» (spec Fase 10 §10.1).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useRef, useState } from "react"

import {
  ProfileDataService,
  SourcesService,
  type Task,
  TasksService,
} from "@/client"
import AtsCompanySearch from "@/components/Sources/AtsCompanySearch"
import { runningTaskOf } from "@/components/Tasks/runningTask"
import TaskProgress, { type TaskState } from "@/components/Tasks/TaskProgress"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "@/lib/errorText"
import { K, profileKey } from "@/lib/queryKeys"
import { waitTask } from "@/lib/waitTask"

export default function FindSources({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const prefs = useQuery({
    queryKey: profileKey(profileId, "preferences"),
    queryFn: () =>
      ProfileDataService.dataGetPreferences({
        path: { profile_id: profileId },
      }).then((r) => r.data),
  })
  const [roles, setRoles] = useState("")
  const [zone, setZone] = useState("")
  // le Preferenze, arrivate in ritardo, non cancellano ciò che l'utente ha già scritto
  const touched = useRef({ roles: false, zone: false })
  useEffect(() => {
    const p = (prefs.data ?? {}) as { roles_wanted?: string[]; zone?: string }
    if (!touched.current.roles) setRoles((p.roles_wanted ?? []).join(", "))
    if (!touched.current.zone) setZone(p.zone ?? "")
  }, [prefs.data])
  const [task, setTask] = useState<Task | null>(null)
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: [K.sources, profileId] })
  const find = useMutation({
    mutationFn: async () => {
      const res = await SourcesService.discoverSources({
        path: { profile_id: profileId },
        body: {
          roles: roles
            .split(",")
            .map((r) => r.trim())
            .filter(Boolean),
          zone: zone.trim() || null,
        },
      })
      setTask(res.data)
      await waitTask(res.data.id ?? "", {
        tries: 400,
        label: "La ricerca di nuove fonti",
        onProgress: setTask,
      })
    },
    onSuccess: () =>
      showSuccessToast("Ricerca finita: le proposte sono qui sotto"),
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: () => {
      setTask(null)
      refresh()
    },
  })
  // stessa query del pannello «Attività»: la barra resta anche se la ricerca è partita prima
  // (cambio di pagina o di scheda) e il pulsante non ne avvia una seconda
  const active = useQuery({
    queryKey: [K.tasksActive],
    queryFn: () => TasksService.activeTasks().then((r) => r.data),
    refetchInterval: (q) =>
      runningTaskOf(q.state.data, "discovery.run") ? 1500 : false,
  })
  const background = runningTaskOf(active.data, "discovery.run")
  const running = find.isPending || Boolean(background)
  const wasRunning = useRef(false)
  useEffect(() => {
    if (wasRunning.current && !background) refresh() // finita in background: proposte aggiornate
    wasRunning.current = Boolean(background)
  })
  const [url, setUrl] = useState("")
  const add = useMutation({
    mutationFn: () =>
      SourcesService.addByHand({
        path: { profile_id: profileId },
        body: { url: url.trim() },
      }),
    onSuccess: () => {
      setUrl("")
      showSuccessToast("Sito aggiunto alle proposte")
    },
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: refresh,
  })
  return (
    <Card>
      <CardHeader>
        <CardTitle>Cerca nuove fonti</CardTitle>
        <p className="text-sm text-muted-foreground">
          Gratis: niente AI. L'AI serve solo per imparare un sito, e prima
          chiede.
        </p>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <form
          className="flex flex-wrap items-end gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            find.mutate()
          }}
        >
          <div className="flex min-w-60 flex-1 flex-col gap-1">
            <Label htmlFor="fonti-mansioni">Mansioni (dalle Preferenze)</Label>
            <Input
              id="fonti-mansioni"
              placeholder="Magazziniere, Carrellista…"
              value={roles}
              onChange={(e) => {
                touched.current.roles = true
                setRoles(e.target.value)
              }}
            />
          </div>
          <div className="flex w-48 flex-col gap-1">
            <Label htmlFor="fonti-zona">Zona</Label>
            <Input
              id="fonti-zona"
              placeholder="Bergamo"
              value={zone}
              onChange={(e) => {
                touched.current.zone = true
                setZone(e.target.value)
              }}
            />
          </div>
          <Button type="submit" disabled={running}>
            {running ? "Ricerca in corso…" : "Cerca nuove fonti"}
          </Button>
        </form>
        {running && (
          <TaskProgress
            task={(task ?? background ?? null) as TaskState | null}
            label="Ricerca di nuove fonti"
          />
        )}
        <div className="border-t pt-4">
          <AtsCompanySearch onPick={setUrl} />
        </div>
        <form
          className="flex flex-wrap items-end gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            add.mutate()
          }}
        >
          <div className="flex min-w-60 flex-1 flex-col gap-1">
            <Label htmlFor="fonti-mano">
              Aggiungi a mano: sito o pagina «lavora con noi»
            </Label>
            <Input
              id="fonti-mano"
              type="url"
              placeholder="https://www.azienda.it/lavora-con-noi"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
            />
          </div>
          <Button
            type="submit"
            variant="outline"
            disabled={!url.trim() || add.isPending}
          >
            {add.isPending ? "Controllo il sito…" : "Aggiungi"}
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}
