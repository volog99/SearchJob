import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { StoriesService } from "@/client"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDate } from "@/lib/dates"
import { K, profileKey } from "@/lib/queryKeys"
import { handleError } from "@/utils"

/** La Banca risposte si cita solo se c'erano domande da portarci. */
export const debriefSaved = (questions: number) =>
  questions > 0
    ? "Riflessione salvata: le domande nuove sono nella Banca risposte"
    : "Riflessione salvata"

/** Scheda di riflessione dopo il colloquio: le domande nuove diventano bozze nella Banca risposte. */
export default function Debrief({
  appId,
  profileId,
}: {
  appId: string
  profileId: string
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [form, setForm] = useState({ domande: "", bene: "", migliorare: "" })
  const [used, setUsed] = useState<string[]>([])
  const stories = useQuery({
    queryKey: [K.stories, profileId],
    queryFn: () =>
      StoriesService.listStories({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const saved = useQuery({
    queryKey: [K.debriefs, appId],
    queryFn: () =>
      StoriesService.listDebriefs({ path: { application_id: appId } }).then(
        (r) => r.data,
      ),
  })
  const questions = () => form.domande.split("\n").filter((q) => q.trim())
  const save = useMutation({
    mutationFn: () =>
      StoriesService.addDebrief({
        path: { application_id: appId },
        body: {
          domande: questions(),
          bene: form.bene,
          migliorare: form.migliorare,
          storie_usate: used,
        },
      }),
    onSuccess: () => {
      showSuccessToast(debriefSaved(questions().length))
      setForm({ domande: "", bene: "", migliorare: "" })
      setUsed([])
      queryClient.invalidateQueries({
        queryKey: profileKey(profileId, "answers"),
      })
      queryClient.invalidateQueries({ queryKey: [K.debriefs, appId] })
    },
    onError: handleError.bind(showErrorToast),
  })
  const area = (key: keyof typeof form, label: string) => (
    <label className="flex flex-col gap-1">
      {label}
      <textarea
        className="min-h-12 rounded-md border px-2 py-1"
        value={form[key]}
        onChange={(e) => setForm({ ...form, [key]: e.target.value })}
      />
    </label>
  )
  const confirmed = (stories.data ?? []).filter((s) => s.confermata)
  return (
    <details className="text-sm" data-testid="riflessione-colloquio">
      <summary className="cursor-pointer font-medium">
        Riflessione dopo il colloquio
      </summary>
      <div className="mt-2 flex flex-col gap-2">
        {(saved.data ?? []).map((d) => (
          <div key={d.id} className="rounded-md border px-3 py-2">
            {d.created_at && (
              <p className="text-muted-foreground">
                Salvata il {formatDate(d.created_at)}
              </p>
            )}
            {(d.domande ?? []).length > 0 && (
              <p>Domande: {(d.domande ?? []).join(" · ")}</p>
            )}
            {d.bene && <p>Bene: {d.bene}</p>}
            {d.migliorare && <p>Da migliorare: {d.migliorare}</p>}
            {(d.storie_usate ?? []).length > 0 && (
              <p>Storie usate: {(d.storie_usate ?? []).join(", ")}</p>
            )}
          </div>
        ))}
        {area("domande", "Domande ricevute (una per riga)")}
        {area("bene", "Cosa è andato bene")}
        {area("migliorare", "Cosa migliorare")}
        {confirmed.length > 0 && (
          <fieldset className="flex flex-wrap gap-3">
            <legend>Storie usate</legend>
            {confirmed.map((s) => (
              <label key={s.id} className="flex items-center gap-1">
                <input
                  type="checkbox"
                  checked={used.includes(s.titolo ?? "")}
                  onChange={(e) =>
                    setUsed(
                      e.target.checked
                        ? [...used, s.titolo ?? ""]
                        : used.filter((t) => t !== s.titolo),
                    )
                  }
                />
                {s.titolo}
              </label>
            ))}
          </fieldset>
        )}
        <Button
          size="sm"
          className="self-start"
          onClick={() => save.mutate()}
          disabled={save.isPending}
        >
          Salva la riflessione
        </Button>
      </div>
    </details>
  )
}
