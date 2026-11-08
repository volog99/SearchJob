import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { JobsService, TasksService } from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"

async function waitTask(id: string): Promise<void> {
  for (let i = 0; i < 90; i++) {
    const { data } = await TasksService.getTask({ path: { task_id: id } })
    if (data.status === "done") return
    if (data.status === "error")
      throw new Error((data.error ?? "Analisi non riuscita").split("\n")[0])
    await new Promise((r) => setTimeout(r, 1500))
  }
  throw new Error("L'analisi sta impiegando troppo: riprova più tardi")
}

export default function AddJobDialog({ profileId }: { profileId: string }) {
  const [url, setUrl] = useState("")
  const [text, setText] = useState("")
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const add = useMutation({
    mutationFn: async () => {
      const res = await JobsService.addJob({
        path: { profile_id: profileId },
        body: { url: url || null, text: text || null },
      })
      await waitTask(res.data.id ?? "")
    },
    onSuccess: () => {
      showSuccessToast("Annuncio analizzato")
      setUrl("")
      setText("")
    },
    onError: (e: Error) => showErrorToast(e.message),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: ["jobs", profileId] }),
  })
  return (
    <Card>
      <CardHeader>
        <CardTitle>Aggiungi annuncio</CardTitle>
      </CardHeader>
      <CardContent>
        <form
          className="flex flex-col gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            if (url || text.trim()) add.mutate()
          }}
        >
          <div className="flex flex-col gap-1">
            <Label htmlFor="job-url">Link dell'annuncio</Label>
            <Input
              id="job-url"
              type="url"
              placeholder="https://…"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
            />
          </div>
          <div className="flex flex-col gap-1">
            <Label htmlFor="job-text">Oppure incolla il testo</Label>
            <textarea
              id="job-text"
              className="min-h-28 rounded-md border bg-background p-2 text-sm"
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
          </div>
          <Button
            type="submit"
            className="self-start"
            disabled={add.isPending || !(url || text.trim())}
          >
            {add.isPending ? "Analisi in corso…" : "Analizza annuncio"}
          </Button>
          <p className="text-xs text-muted-foreground">
            La ricerca automatica sulle fonti arriva nella Fase 2.
          </p>
        </form>
      </CardContent>
    </Card>
  )
}
