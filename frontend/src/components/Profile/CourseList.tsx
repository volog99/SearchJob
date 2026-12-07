// Elenco di corsi trovati: cifre (o «non indicato»), riassunto AI al clic, «Segna come seguito» e i link ai
// cataloghi che non si leggono in automatico.
import { useMutation } from "@tanstack/react-query"
import { useState } from "react"

import { type CourseItem, CoursesService, type SearchLink } from "@/client"
import { useAiCost } from "@/components/Common/AiCost"
import Technical from "@/components/Common/Technical"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"
import { courseFacts, linksByGap, priceLabel, scoreLines } from "./courseText"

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

function ScoreBadge({ course }: { course: CourseItem }) {
  const lines = scoreLines(course.parts ?? {})
  if (!lines.length) return null
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <button type="button" className="rounded-full">
          <Badge variant="outline">
            Adatto {Math.round((course.score ?? 0) * 100)}%
          </Badge>
        </button>
      </TooltipTrigger>
      <TooltipContent>
        {lines.map((line) => (
          <p key={line}>{line}</p>
        ))}
      </TooltipContent>
    </Tooltip>
  )
}

/** Un gruppo di link per competenza; con più competenze ogni riga dice quale. */
export function CourseLinks({ links }: { links: SearchLink[] }) {
  const groups = linksByGap(links)
  return groups.map(([gap, group]) => (
    <p key={gap} className="flex flex-wrap gap-3 text-xs">
      {groups.length > 1 && <span className="font-medium">{gap}:</span>}
      {group.map((l) => (
        <a
          key={l.name}
          className="text-primary underline"
          href={l.url}
          target="_blank"
          rel="noreferrer"
        >
          Cerca su {l.name}
        </a>
      ))}
    </p>
  ))
}

export default function CourseList({
  profileId,
  items,
  summaryTokens,
}: {
  profileId: string
  items: CourseItem[]
  summaryTokens: number
}) {
  const { showSuccessToast, showErrorToast } = useCustomToast()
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
    onSuccess: (data, id) => setSummaries((s) => ({ ...s, [id]: data })),
    onError: handleError.bind(showErrorToast),
  })
  const taken = useMutation({
    mutationFn: (c: { title: string; url: string }) =>
      CoursesService.markTaken({
        path: { profile_id: profileId },
        body: { title: c.title, url: c.url },
      }),
    onSuccess: (_, c) => {
      setDone((d) => [...d, c.url])
      showSuccessToast("Corso aggiunto al registro delle attività")
    },
    onError: handleError.bind(showErrorToast),
  })
  return (
    <ul className="flex flex-col gap-2">
      {items.map((c) => {
        const summary = (c.id && summaries[c.id]) || c.summary
        return (
          <li key={c.url} className="flex flex-wrap items-center gap-2">
            <a
              className="text-primary min-w-0 break-words underline"
              href={c.url}
              target="_blank"
              rel="noreferrer"
            >
              {c.title}
            </a>
            {c.provider && (
              <span className="text-muted-foreground">{c.provider}</span>
            )}
            {!c.fallback && <ScoreBadge course={c} />}
            {!c.fallback && (
              <Badge variant={c.free ? "secondary" : "outline"}>
                {priceLabel(c)}
              </Badge>
            )}
            {!c.fallback && (
              <span className="text-muted-foreground text-xs">
                {courseFacts(c)}
              </span>
            )}
            {c.deadline && (
              <span className="text-xs">
                iscrizioni entro{" "}
                {new Date(String(c.deadline)).toLocaleDateString("it-IT")}
              </span>
            )}
            {c.id && !c.fallback && !summary && (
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
                  {new Intl.NumberFormat("it-IT").format(summaryTokens)} token)
                </Technical>
              </Button>
            )}
            {summary && (
              <CourseSummary data={summary as Record<string, unknown>} />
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
        )
      })}
    </ul>
  )
}
