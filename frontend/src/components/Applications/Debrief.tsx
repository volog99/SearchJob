import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { StoriesService } from "@/client"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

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
    queryKey: ["stories", profileId],
    queryFn: () =>
      StoriesService.listStories({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const save = useMutation({
    mutationFn: () =>
      StoriesService.addDebrief({
        path: { application_id: appId },
        body: {
          domande: form.domande.split("\n").filter((q) => q.trim()),
          bene: form.bene,
          migliorare: form.migliorare,
          storie_usate: used,
        },
      }),
    onSuccess: () => {
      showSuccessToast(
        "Riflessione salvata: le domande nuove sono nella Banca risposte",
      )
      setForm({ domande: "", bene: "", migliorare: "" })
      setUsed([])
      queryClient.invalidateQueries({ queryKey: ["answers", profileId] })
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
