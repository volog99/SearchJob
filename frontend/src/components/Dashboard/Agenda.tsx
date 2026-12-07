// «Prossimo impegno» e «Poi, in agenda» (prototipo, R9 dal critico R4): colloqui e scadenze dei prossimi 30 giorni.
import { Link } from "@tanstack/react-router"
import type { ReactNode } from "react"

import type { AgendaOut } from "@/client"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { countdownLabel, dayLabel, timeLabel } from "@/lib/agenda"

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

export default function Agenda({
  agenda,
  now,
}: {
  agenda?: AgendaOut
  now?: Date
}) {
  if (!agenda) return null
  const { next, later } = agenda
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
                  {timeLabel(next)}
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
                <span className="text-muted-foreground text-xs">
                  {next.place}
                </span>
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
                        <span className="min-w-0 truncate">
                          {item.kind === "scadenza" ? "Scade: " : ""}
                          {item.title}
                        </span>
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
