// Eventi della ricerca, fonte per fonte, in diretta (F16): risposta con il numero, errore, nuovo tentativo.
// Il flusso (SSE) è lo stesso lettore del Monitor (`useLiveStream`); l'elenco vive solo mentre la ricerca gira.
import { Check, CircleAlert, RotateCw } from "lucide-react"
import { useState } from "react"

import { SavedSearchesService, type SearchEventOut } from "@/client"
import { useLiveStream } from "@/hooks/useLiveStream"
import { cn } from "@/lib/utils"

/** Come si legge un evento: frase breve, senza nomi tecnici. */
export function eventText(
  e: Pick<SearchEventOut, "source" | "state" | "count" | "message">,
): {
  text: string
  tone: "ok" | "warn" | "retry" | "info"
} {
  const n = e.count ?? 0
  switch (e.state) {
    case "risposta":
      return {
        text: `${e.source}: ${n === 0 ? "nessun annuncio" : n === 1 ? "1 annuncio" : `${n} annunci`}`,
        tone: "ok",
      }
    case "errore":
      return {
        text: `${e.source}: non ha risposto${e.message ? ` (${e.message})` : ""}`,
        tone: "warn",
      }
    case "nuovo_tentativo":
      return { text: `${e.source}: riprovo`, tone: "retry" }
    case "da_configurare":
    case "da_aggiornare":
      return {
        text: `${e.source}: da sistemare${e.message ? ` (${e.message})` : ""}`,
        tone: "warn",
      }
    case "fermata":
      return {
        text: `Ricerca fermata: tenuti i ${n} annunci raccolti`,
        tone: "info",
      }
    default:
      return { text: e.source, tone: "info" }
  }
}

export function EventList({ events }: { events: SearchEventOut[] }) {
  if (!events.length) return null
  return (
    <ul
      aria-label="Fonti lette"
      data-testid="eventi-ricerca"
      className="flex flex-col gap-1 text-[13px]"
    >
      {events.map((e) => {
        const { text, tone } = eventText(e)
        const Icon =
          tone === "ok" ? Check : tone === "retry" ? RotateCw : CircleAlert
        return (
          <li
            key={`${e.run_id}:${e.seq}`}
            data-state={e.state}
            className={cn(
              "flex items-center gap-2",
              tone === "warn" ? "text-warning" : "text-muted-foreground",
            )}
          >
            <Icon className="size-3.5 shrink-0" aria-hidden="true" />
            {text}
          </li>
        )
      })}
    </ul>
  )
}

export default function SearchEvents({ profileId }: { profileId: string }) {
  const [events, setEvents] = useState<SearchEventOut[]>([])
  useLiveStream<SearchEventOut>({
    open: (options) =>
      SavedSearchesService.searchesSearchEvents({
        path: { profile_id: profileId },
        ...options,
      }),
    entryEvent: "evento",
    onEntry: (e) =>
      setEvents((prev) => {
        const same = prev.length > 0 && prev[0].run_id === e.run_id
        const base = same ? prev : [] // una ricerca nuova riparte da capo
        return base.some((x) => x.seq === e.seq) ? base : [...base, e]
      }),
    onReset: () => setEvents([]),
    onClear: () => setEvents([]),
  })
  return <EventList events={events} />
}
