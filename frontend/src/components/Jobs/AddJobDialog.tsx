import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { JobsService } from "@/client"
import DisabledHint from "@/components/Common/DisabledHint"
import { jobInputHint } from "@/components/Common/disabledReasons"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { waitTask } from "@/lib/waitTask"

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
      await waitTask(res.data.id ?? "", { label: "L'analisi" })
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
  const hint = jobInputHint(url, text)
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
            aria-describedby={hint ? "job-hint" : undefined}
          >
            {add.isPending ? "Analisi in corso…" : "Analizza annuncio"}
          </Button>
          <DisabledHint id="job-hint" reason={hint} />
        </form>
      </CardContent>
    </Card>
  )
}
