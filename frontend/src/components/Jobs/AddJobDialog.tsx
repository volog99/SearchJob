// «Aggiungi annuncio» (grafica 2026-11-10 §6): un pulsante nella testata apre la finestra con link o testo.
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Plus } from "lucide-react"
import { useState } from "react"

import { JobsService } from "@/client"
import DisabledHint from "@/components/Common/DisabledHint"
import { jobInputHint } from "@/components/Common/disabledReasons"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { waitTask } from "@/lib/waitTask"

export default function AddJobDialog({ profileId }: { profileId: string }) {
  const [open, setOpen] = useState(false)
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
      setOpen(false)
    },
    onError: (e: Error) => showErrorToast(e.message),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.jobs, profileId] }),
  })
  const hint = jobInputHint(url, text)
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="secondary">
          <Plus className="size-4" aria-hidden="true" />
          Aggiungi annuncio
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Aggiungi annuncio</DialogTitle>
          <DialogDescription>
            Incolla il link o il testo: lo analizziamo e ti diciamo quanto è
            adatto a te.
          </DialogDescription>
        </DialogHeader>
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
              className="min-h-28 rounded-[6px] border bg-background p-2 text-sm"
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
      </DialogContent>
    </Dialog>
  )
}
