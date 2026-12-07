// «Prossimo impegno» e «Poi, in agenda» (prototipo, R9 dal critico R4): colloqui e scadenze dei prossimi 30 giorni.
import { Link } from "@tanstack/react-router"
import { ArrowRight } from "lucide-react"
import type { ReactNode } from "react"

import type { AgendaItem, AgendaOut } from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { useNow } from "@/hooks/useNow"
import { countdownLabel, dayLabel, rangeLabel, todayLine } from "@/lib/agenda"

function To({
  link,
  className,
  children,
}: {
  link: string
  className?: string
  children: ReactNode
}) {
  return (
    <Link
      to={link.split("?")[0]}
      search={Object.fromEntries(new URLSearchParams(link.split("?")[1] ?? ""))}
      className={className}
    >
      {children}
    </Link>
  )
}

/** «Prepara il colloquio» (la pagina del colloquio della candidatura) e la copia dell'annuncio salvata. */
function Actions({ item }: { item: AgendaItem }) {
  if (item.kind !== "colloquio" || !item.application_id) return null
  return (
    <div className="mt-3 flex flex-wrap gap-2">
      <Button size="sm" asChild>
        <Link
          to="/candidatura/colloquio/$id"
          params={{ id: item.application_id }}
        >
          {item.prep_ready
            ? "Rileggi la scheda del colloquio"
            : "Prepara il colloquio"}
        </Link>
      </Button>
      {item.job_id && (
        <Button size="sm" variant="outline" asChild>
          <Link to="/annunci" search={{ annuncio: item.job_id }}>
            Rileggi l'annuncio
          </Link>
        </Button>
      )}
    </div>
  )
}

export default function Agenda({
  agenda,
  now: nowProp,
}: {
  agenda?: AgendaOut
  now?: Date
}) {
  const clock = useNow(60_000) // il conto alla rovescia scorre da solo
  if (!agenda) return null
  const now = nowProp ?? clock
  const { next, later } = agenda
  const line = todayLine(agenda, now)
  return (
    <Card data-testid="agenda">
      <CardHeader>
        <CardTitle>Agenda</CardTitle>
      </CardHeader>
      <CardContent className="text-sm">
        {!next ? (
          <p className="text-muted-foreground" data-testid="agenda-vuota">
            Nessun impegno nei prossimi 30 giorni: i colloqui e le scadenze
            degli annunci salvati compaiono qui.
          </p>
        ) : (
          <div className="grid gap-4 sm:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] sm:gap-8">
            <div className="rounded-md border-l-[3px] border-primary bg-primary/5 px-4 py-3">
              <div className="text-muted-foreground text-xs">
                Prossimo impegno
              </div>
              <To link={next.link} className="hover:underline">
                <span className="font-mono text-2xl tabular-nums">
                  {rangeLabel(next)}
                </span>{" "}
                <span className="text-muted-foreground">
                  {dayLabel(next.when, now)}
                </span>
                {countdownLabel(next, now) && (
                  <span className="text-muted-foreground">
                    {" · "}
                    <b className="text-foreground">
                      {countdownLabel(next, now)}
                    </b>
                  </span>
                )}
                <span className="block font-medium">{next.title}</span>
              </To>
              {next.place && (
                <span className="text-muted-foreground block text-xs">
                  {next.place}
                </span>
              )}
              <Actions item={next} />
              {line.length > 1 && (
                <ul
                  aria-label="Linea del giorno"
                  className="text-muted-foreground mt-3 flex flex-wrap gap-x-3 gap-y-1 border-t pt-2 text-xs"
                >
                  {line.map((i) => (
                    <li key={`${i.kind}-${i.link}-${i.when}`}>
                      <span className="font-mono">{rangeLabel(i)}</span>{" "}
                      {i.title}
                    </li>
                  ))}
                </ul>
              )}
            </div>
            {later.length > 0 && (
              <div>
                <h3 className="text-muted-foreground mb-1 text-xs">
                  Poi, in agenda
                </h3>
                <ul className="flex flex-col gap-1">
                  {later.map((item) => (
                    <li key={`${item.kind}-${item.link}-${item.when}`}>
                      <To
                        link={item.link}
                        className="flex items-baseline gap-2 hover:underline"
                      >
                        <span className="text-muted-foreground w-32 shrink-0 text-xs">
                          {dayLabel(item.when, now)}
                        </span>
                        <span className="text-muted-foreground w-24 shrink-0 font-mono text-xs">
                          {item.kind === "colloquio" ? rangeLabel(item) : ""}
                        </span>
                        <span className="min-w-0 flex-1 truncate">
                          {item.kind === "scadenza" ? "Scade: " : ""}
                          {item.title}
                        </span>
                        {item.prep_ready && (
                          <span className="text-muted-foreground shrink-0 text-xs">
                            scheda pronta
                          </span>
                        )}
                        <ArrowRight
                          className="text-muted-foreground size-3.5 shrink-0"
                          aria-hidden
                        />
                      </To>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
