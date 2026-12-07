// «Cerca corsi gratuiti» per una lacuna (spec Corsi gratuiti §2, §3): ricerca web solo al clic.
import { useMutation } from "@tanstack/react-query"
import { useEffect, useRef, useState } from "react"

import { type CoursesOut, CoursesService } from "@/client"
import { useAiCost } from "@/components/Common/AiCost"
import Technical from "@/components/Common/Technical"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

function CourseSummary({ data }: { data: Record<string, unknown> }) {
  const rows: [string, unknown][] = [
    ["Durata", data.durata],
    ["Sede", data.sede],
    ["Costo", data.costo],
    ["Iscrizioni entro", data.scadenza_iscrizioni],
  ]
  const req = (data.requisiti as string[] | undefined) ?? []
  return (
    <div
      className="w-full rounded-md border p-2 text-xs"
      data-testid="riassunto-corso"
    >
      <p>{String(data.riassunto ?? "")}</p>
      {rows
        .filter(([, v]) => v)
        .map(([k, v]) => (
          <p key={k}>
            <b>{k}:</b> {String(v)}
          </p>
        ))}
      {req.length > 0 && (
        <p>
          <b>Requisiti:</b> {req.join("; ")}
        </p>
      )}
      <p className="text-muted-foreground">
        Riassunto dell'AI: controlla sulla pagina del corso.
      </p>
    </div>
  )
}

export default function FreeCourses({
  profileId,
  gap,
  autoStart = false,
}: {
  profileId: string
  gap: string
  /** Il clic è già stato fatto da chi lo monta: si cerca subito. */
  autoStart?: boolean
}) {
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [out, setOut] = useState<CoursesOut | null>(null)
  const [done, setDone] = useState<string[]>([])
  const [summaries, setSummaries] = useState<
    Record<string, Record<string, unknown>>
  >({})
  const cost = useAiCost("lettore_corsi")
  const summarize = useMutation({
    mutationFn: (id: string) =>
      CoursesService.summarizeCourse({
        path: { profile_id: profileId, course_id: id },
      }).then((r) => r.data),
    onSuccess: (data, id) => setSummaries({ ...summaries, [id]: data }),
    onError: handleError.bind(showErrorToast),
  })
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
  const started = useRef(false)
  // biome-ignore lint/correctness/useExhaustiveDependencies: una sola ricerca al montaggio
  useEffect(() => {
    if (!autoStart || started.current) return
    started.current = true
    find.mutate()
  }, [])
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
            {c.id && !c.fallback && !(c.summary || summaries[c.id]) && (
              <Button
                size="sm"
                variant="outline"
                disabled={summarize.isPending}
                onClick={() => c.id && summarize.mutate(c.id)}
              >
                Riassumi con l'AI {cost && `(${cost})`}
                <Technical>
                  {" "}
                  (al massimo ~
                  {new Intl.NumberFormat("it-IT").format(
                    out.summary_tokens ?? 0,
                  )}{" "}
                  token)
                </Technical>
              </Button>
            )}
            {c.id && (c.summary || summaries[c.id]) && (
              <CourseSummary
                data={(c.summary ?? summaries[c.id]) as Record<string, unknown>}
              />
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
