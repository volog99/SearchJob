import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { ProfileDataService } from "@/client"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { profileKey } from "@/lib/queryKeys"

export default function AnswerBank({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { data } = useQuery({
    queryKey: profileKey(profileId, "answers"),
    queryFn: () =>
      ProfileDataService.dataListAnswers({
        path: { profile_id: profileId },
      }).then((r) => r.data),
  })
  const [drafts, setDrafts] = useState<Record<string, string>>({})
  const save = useMutation({
    mutationFn: ({ question, answer }: { question: string; answer: string }) =>
      ProfileDataService.dataSaveAnswer({
        path: { profile_id: profileId },
        body: { question, answer },
      }),
    onSettled: () =>
      queryClient.invalidateQueries({
        queryKey: profileKey(profileId, "answers"),
      }),
  })
  const answers = data ?? []
  const pending = answers.filter((a) => a.pending)
  return (
    <details className="rounded-lg border p-4">
      <summary className="cursor-pointer text-sm font-semibold">
        Banca risposte · {answers.length - pending.length} pronte
        {pending.length ? (
          <span className="text-warning">
            {" "}
            · {pending.length} nuove domande
          </span>
        ) : null}
      </summary>
      <div className="mt-3 flex flex-col gap-2">
        {answers.map((a) => (
          <form
            key={a.id}
            className="flex flex-wrap items-center gap-2 text-sm"
            onSubmit={(e) => {
              e.preventDefault()
              save.mutate({
                question: a.question,
                answer: drafts[a.id ?? ""] ?? a.answer ?? "",
              })
            }}
          >
            <span className="min-w-48 flex-1">{a.question}</span>
            <Input
              aria-label={a.question}
              className="max-w-xs"
              defaultValue={a.answer ?? ""}
              onChange={(e) =>
                setDrafts({ ...drafts, [a.id ?? ""]: e.target.value })
              }
            />
            <Button
              size="sm"
              variant="outline"
              type="submit"
              aria-label={`Salva la risposta: ${a.question}`}
            >
              Salva
            </Button>
          </form>
        ))}
        {answers.length === 0 && (
          <p className="text-sm text-muted-foreground">
            Le risposte compariranno dopo aver caricato il CV.
          </p>
        )}
      </div>
    </details>
  )
}
