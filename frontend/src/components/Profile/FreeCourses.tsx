// «Cerca corsi gratuiti» per una lacuna (spec Corsi gratuiti §2, §3): ricerca web solo al clic.
import { useMutation } from "@tanstack/react-query"
import { useState } from "react"

import { type CoursesOut, CoursesService } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

export default function FreeCourses({
  profileId,
  gap,
}: {
  profileId: string
  gap: string
}) {
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [out, setOut] = useState<CoursesOut | null>(null)
  const [done, setDone] = useState<string[]>([])
  const find = useMutation({
    mutationFn: () =>
      CoursesService.searchCourses({
        path: { profile_id: profileId },
        body: { gap },
      }).then((r) => r.data),
    onSuccess: setOut,
    onError: handleError.bind(showErrorToast),
  })
  const taken = useMutation({
    mutationFn: (c: { title: string; url: string }) =>
      CoursesService.markTaken({
        path: { profile_id: profileId },
        body: { title: c.title, url: c.url },
      }),
    onSuccess: (_, c) => {
      setDone([...done, c.url])
      showSuccessToast("Corso aggiunto al registro delle attività")
    },
    onError: handleError.bind(showErrorToast),
  })
  if (!out)
    return (
      <Button
        size="sm"
        variant="outline"
        onClick={() => find.mutate()}
        disabled={find.isPending}
      >
        {find.isPending ? "Cerco…" : "Cerca corsi gratuiti"}
      </Button>
    )
  return (
    <div className="flex flex-col gap-2" data-testid={`corsi-${gap}`}>
      {out.notice && (
        <p className="text-xs text-muted-foreground">{out.notice}</p>
      )}
      <ul className="flex flex-col gap-2">
        {out.items.map((c) => (
          <li key={c.url} className="flex flex-wrap items-center gap-2">
            <a
              className="text-primary underline"
              href={c.url}
              target="_blank"
              rel="noreferrer"
            >
              {c.title}
            </a>
            {c.provider && (
              <span className="text-muted-foreground">{c.provider}</span>
            )}
            {!c.fallback &&
              (c.free ? (
                <Badge variant="secondary">gratuito/finanziato</Badge>
              ) : (
                <Badge variant="outline">a pagamento?</Badge>
              ))}
            {c.deadline && (
              <span className="text-xs">
                iscrizioni entro{" "}
                {new Date(String(c.deadline)).toLocaleDateString("it-IT")}
              </span>
            )}
            <Button
              size="sm"
              variant="ghost"
              disabled={done.includes(c.url) || taken.isPending}
              onClick={() => taken.mutate({ title: c.title, url: c.url })}
            >
              {done.includes(c.url) ? "Seguito ✓" : "Segna come seguito"}
            </Button>
          </li>
        ))}
      </ul>
    </div>
  )
}
