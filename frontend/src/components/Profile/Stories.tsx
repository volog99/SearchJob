import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { StoriesService, type Story } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useCustomToast from "@/hooks/useCustomToast"
import { refetchAfterWrite } from "@/lib/queryKeys"
import { handleError } from "@/utils"

const FIELDS = [
  ["situazione", "Situazione"],
  ["compito", "Compito"],
  ["azione", "Azione"],
  ["risultato", "Risultato"],
  ["riflessione", "Riflessione"],
] as const

function StoryForm({ story, onDone }: { story: Story; onDone: () => void }) {
  const { showErrorToast } = useCustomToast()
  const [draft, setDraft] = useState(story)
  const confirm = useConfirm()
  const save = useMutation({
    mutationFn: (confermata: boolean) =>
      StoriesService.updateStory({
        path: { story_id: story.id ?? "" },
        body: { ...draft, confermata, competenze: draft.competenze ?? [] },
      }),
    onSuccess: onDone,
    onError: handleError.bind(showErrorToast),
  })
  const remove = useMutation({
    mutationFn: () =>
      StoriesService.deleteStory({ path: { story_id: story.id ?? "" } }),
    onSuccess: onDone,
    onError: handleError.bind(showErrorToast),
  })
  return (
    <li className="flex flex-col gap-2 border-t pt-3" data-testid="storia">
      <div className="flex flex-wrap items-center gap-2">
        <input
          aria-label="Titolo della storia"
          className="flex-1 rounded-md border px-2 py-1 font-medium touch:min-h-10"
          value={draft.titolo ?? ""}
          onChange={(e) => setDraft({ ...draft, titolo: e.target.value })}
        />
        {!story.confermata && <Badge variant="outline">Da confermare</Badge>}
      </div>
      {FIELDS.map(([key, label]) => (
        <label key={key} className="flex flex-col gap-1 text-sm">
          {label}
          <textarea
            aria-label={`${label} di ${story.titolo}`}
            className="min-h-12 rounded-md border px-2 py-1"
            placeholder={draft[key] ? undefined : "Da completare"}
            value={draft[key] ?? ""}
            onChange={(e) => setDraft({ ...draft, [key]: e.target.value })}
          />
        </label>
      ))}
      <span className="flex gap-2">
        <Button
          disabled={save.isPending}
          size="sm"
          onClick={() => save.mutate(true)}
        >
          Conferma storia
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={remove.isPending}
          onClick={async () => {
            const title = story.titolo?.trim()
            const ok = await confirm({
              title: title
                ? `Eliminare la storia «${title}»?`
                : "Eliminare questa storia?",
              description: "La storia sparisce dal profilo e non si recupera.",
              confirmLabel: "Elimina",
            })
            if (ok) remove.mutate()
          }}
        >
          Elimina
        </Button>
      </span>
    </li>
  )
}

/** Storie STAR+R del profilo: proposte dal Coach, completate e confermate dall'utente. */
export default function Stories({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const key = ["stories", profileId]
  const stories = useQuery({
    queryKey: key,
    queryFn: () =>
      StoriesService.listStories({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const refresh = () => refetchAfterWrite(queryClient, key) // anche a elenco ancora in caricamento
  const propose = useMutation({
    mutationFn: () =>
      StoriesService.propose({ path: { profile_id: profileId } }),
    onSuccess: refresh,
    onError: handleError.bind(showErrorToast),
  })
  const add = useMutation({
    mutationFn: () =>
      StoriesService.createStory({
        path: { profile_id: profileId },
        body: { titolo: "Nuova storia" },
      }),
    onSuccess: refresh,
    onError: handleError.bind(showErrorToast),
  })
  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
        <CardTitle>Storie per i colloqui</CardTitle>
        <span className="flex gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => propose.mutate()}
            disabled={propose.isPending}
          >
            {propose.isPending ? "Preparo le storie…" : "Proponi storie"}
          </Button>
          <Button
            disabled={add.isPending}
            size="sm"
            variant="outline"
            onClick={() => add.mutate()}
          >
            Nuova storia
          </Button>
        </span>
      </CardHeader>
      <CardContent className="flex flex-col gap-2 text-sm">
        <p className="text-muted-foreground">
          Situazione, Compito, Azione, Risultato, Riflessione: 5–10 esperienze
          da raccontare. Il Coach parte dalla tua scheda e lascia vuoto ciò che
          non sa: completalo tu e conferma.
        </p>
        <ul className="flex flex-col gap-3">
          {(stories.data ?? []).map((s) => (
            <StoryForm key={s.id} story={s} onDone={refresh} />
          ))}
        </ul>
      </CardContent>
    </Card>
  )
}
