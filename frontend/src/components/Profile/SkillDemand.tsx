// Competenze richieste negli annunci raccolti (spec funzioni utili §2.3): calcolo sul PC, corsi solo al clic.
import { useQuery } from "@tanstack/react-query"
import { useState } from "react"

import { AffinityService, type SkillDemand as Item } from "@/client"
import Box from "@/components/Box/Box"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { errorText } from "@/lib/errorText"
import { profileKey } from "@/lib/queryKeys"
import FreeCourses from "./FreeCourses"

/** Larghezza della barra rispetto alla competenza più citata (mai invisibile). */
export const barWidth = (count: number, max: number) =>
  Math.max(4, Math.round((100 * count) / Math.max(1, max)))

function Row({
  profileId,
  item,
  max,
}: {
  profileId: string
  item: Item
  max: number
}) {
  const [courses, setCourses] = useState(false)
  return (
    <li
      className="flex flex-col gap-1 border-t p-4 first:border-t-0"
      data-testid="competenza-richiesta"
    >
      <div className="flex flex-wrap items-center gap-2">
        <span className="min-w-0 flex-1 font-medium break-words">
          {item.label}
        </span>
        <Badge variant={item.have ? "secondary" : "outline"}>
          {item.have ? "ce l'hai" : "manca"}
        </Badge>
      </div>
      <div className="h-2 rounded-full bg-muted" aria-hidden="true">
        <div
          className="h-2 rounded-full bg-primary"
          style={{ width: `${barWidth(item.count, max)}%` }}
        />
      </div>
      <span className="text-muted-foreground text-xs">
        in {item.count} {item.count === 1 ? "annuncio" : "annunci"} ·
        somiglianza {Math.round((item.score ?? 0) * 100)}%
      </span>
      {!item.have &&
        (courses ? (
          <FreeCourses profileId={profileId} gap={item.course_query} />
        ) : (
          <Button
            size="sm"
            variant="outline"
            className="self-start"
            aria-label={`Trova un corso: ${item.label}`}
            onClick={() => setCourses(true)}
          >
            Trova un corso
          </Button>
        ))}
    </li>
  )
}

export default function SkillDemand({ profileId }: { profileId: string }) {
  const data = useQuery({
    queryKey: profileKey(profileId, "skill-demand"),
    queryFn: () =>
      AffinityService.skillDemand({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    refetchInterval: (q) =>
      q.state.data?.status === "preparing" ? 3000 : false,
    meta: { errorToast: false },
  })
  const items = data.data?.items ?? []
  const message = data.isError ? errorText(data.error) : data.data?.message
  const max = Math.max(0, ...items.map((i) => i.count))
  return (
    <Box id="profilo-competenze" title="Competenze richieste" tint="none">
      <div data-testid="competenze-richieste" className="flex flex-col text-sm">
        {(data.isLoading || message) && (
          <p className="text-muted-foreground p-4">
            {data.isLoading ? "Leggo gli annunci…" : message}
          </p>
        )}
        {!!items.length && (
          <ul>
            {items.map((item) => (
              <Row key={item.uri} profileId={profileId} item={item} max={max} />
            ))}
          </ul>
        )}
        <p className="text-muted-foreground border-t p-4 text-xs">
          Negli annunci raccolti negli ultimi 60 giorni. Calcolo sul tuo PC con
          le competenze ESCO della Commissione europea.
        </p>
      </div>
    </Box>
  )
}
