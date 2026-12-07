// Competenze richieste negli annunci raccolti (spec funzioni utili §2.3): calcolo sul PC, corsi solo al clic.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { Check, Minus } from "lucide-react"
import { useEffect, useState } from "react"

import { AffinityService, type SkillDemand as Item } from "@/client"
import Box from "@/components/Box/Box"
import EscoDownload from "@/components/Common/EscoDownload"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import { errorText } from "@/lib/errorText"
import { profileKey } from "@/lib/queryKeys"
import FreeCourses from "./FreeCourses"

const SHOWN = 5

/** Larghezza della barra rispetto alla competenza più citata (mai invisibile). */
export const barWidth = (count: number, max: number) =>
  Math.max(4, Math.round((100 * count) / Math.max(1, max)))

/** Quanto è sicuro il riconoscimento, in parole (il numero sta nel suggerimento al passaggio). */
export const confidence = (score: number) =>
  score >= 0.75 ? "sicurezza alta" : "sicurezza media"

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
  const score = item.score ?? 0
  return (
    <li
      className="flex flex-col gap-1 border-t p-4 first:border-t-0"
      data-testid="competenza-richiesta"
    >
      <div className="flex flex-wrap items-center gap-2">
        <span className="min-w-0 flex-1 font-medium break-words">
          {item.label}
        </span>
        <Badge tone={item.have ? "success" : "warning"}>
          {item.have ? (
            <Check aria-hidden="true" />
          ) : (
            <Minus aria-hidden="true" />
          )}
          {item.have ? "ce l'hai" : "manca"}
        </Badge>
      </div>
      <div className="h-2 rounded-full bg-surface-3" aria-hidden="true">
        <div
          className="h-2 rounded-full bg-foreground-secondary"
          style={{ width: `${barWidth(item.count, max)}%` }}
        />
      </div>
      <span className="text-muted-foreground text-xs">
        in {item.count} {item.count === 1 ? "annuncio" : "annunci"} ·{" "}
        <Tooltip>
          <TooltipTrigger asChild>
            <button type="button" className="underline decoration-dotted">
              {confidence(score)}
            </button>
          </TooltipTrigger>
          <TooltipContent>
            somiglianza {Math.round(score * 100)}%
          </TooltipContent>
        </Tooltip>
      </span>
      {!item.have &&
        (courses ? (
          <FreeCourses
            profileId={profileId}
            gap={item.course_query}
            autoStart
          />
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
  const queryClient = useQueryClient()
  const [all, setAll] = useState(false)
  const key = profileKey(profileId, "skill-demand")
  const path = { profile_id: profileId }
  const data = useQuery({
    queryKey: key,
    queryFn: () => AffinityService.skillDemand({ path }).then((r) => r.data),
    refetchInterval: (q) =>
      q.state.data?.status === "preparing" ? 3000 : false,
    meta: { errorToast: false },
  })
  const prepare = useMutation({
    mutationFn: () =>
      AffinityService.skillDemandPrepare({ path }).then((r) => r.data),
    onSuccess: (view) => queryClient.setQueryData(key, view),
    meta: { errorToast: false },
  })
  const status = data.data?.status
  // la lettura non scrive: se c'è da preparare, la pagina lo chiede una volta
  // biome-ignore lint/correctness/useExhaustiveDependencies: parte quando cambia lo stato o il profilo
  useEffect(() => {
    if (status === "todo") prepare.mutate()
  }, [status, profileId])
  const items = data.data?.items ?? []
  const failure = data.error ?? prepare.error
  const message = failure ? errorText(failure) : data.data?.message
  const max = Math.max(0, ...items.map((i) => i.count))
  return (
    <Box id="profilo-competenze" title="Competenze richieste" tint="none">
      <div data-testid="competenze-richieste" className="flex flex-col text-sm">
        {data.isLoading && (
          <div className="flex flex-col gap-3 p-4">
            <Skeleton className="h-4 w-2/3" />
            <Skeleton className="h-2 w-full" />
            <Skeleton className="h-4 w-1/2" />
            <Skeleton className="h-2 w-full" />
          </div>
        )}
        <div aria-live="polite">
          {message && <p className="text-muted-foreground p-4">{message}</p>}
        </div>
        {(failure || status === "error") && (
          <Button
            size="sm"
            variant="outline"
            className="mx-4 mb-4 self-start"
            disabled={prepare.isPending || data.isFetching}
            onClick={() => {
              prepare.reset()
              if (data.error) data.refetch()
              else prepare.mutate()
            }}
          >
            Riprova
          </Button>
        )}
        {status === "no_esco" && (
          <EscoDownload onReady={() => data.refetch()} />
        )}
        {status === "no_model" && (
          <Button
            size="sm"
            variant="outline"
            className="mx-4 mb-4 self-start"
            asChild
          >
            <Link to="/settings/$section" params={{ section: "valutazione" }}>
              Scarica il modello
            </Link>
          </Button>
        )}
        {status === "ok" && !items.length && (
          <Button
            size="sm"
            variant="outline"
            className="mx-4 mb-4 self-start"
            asChild
          >
            <Link to="/annunci">Vai agli annunci</Link>
          </Button>
        )}
        {!!items.length && (
          <>
            <p className="text-muted-foreground px-4 pt-3 text-xs">
              {data.data?.all_ads
                ? "da tutti gli annunci"
                : "dagli annunci della tua mansione"}{" "}
              degli ultimi 60 giorni
            </p>
            <ul>
              {(all ? items : items.slice(0, SHOWN)).map((item) => (
                <Row
                  key={item.uri}
                  profileId={profileId}
                  item={item}
                  max={max}
                />
              ))}
            </ul>
            {items.length > SHOWN && (
              <Button
                size="sm"
                variant="ghost"
                className="mx-4 mb-2 self-start"
                aria-expanded={all}
                onClick={() => setAll(!all)}
              >
                {all ? "Mostra meno" : `Mostra tutte (${items.length})`}
              </Button>
            )}
          </>
        )}
        <p className="text-muted-foreground border-t p-4 text-xs">
          Calcolo sul tuo PC con le competenze ESCO della Commissione europea.
        </p>
      </div>
    </Box>
  )
}
