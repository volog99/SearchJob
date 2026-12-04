// Riepilogo dell'ultima ricerca (grafica 2026-11-10 §6): una riga sotto il titolo, «Ultima ricerca: oggi 08:10 ·
// 40 raccolti · 12 nuovi · 2 sopra soglia»; gli errori in ambra sulla riga dopo, poi le note del giro (informazioni,
// es. fonti rinviate dal tetto del modello locale) in grigio. Solo span: vive in un <p>.
import type { SearchRun } from "@/client"
import { formatDateTime, serverDate } from "@/lib/dates"
import { isFinishedRun } from "./searchRun"

const ROME = "Europe/Rome"
const day = (d: Date) => d.toLocaleDateString("sv-SE", { timeZone: ROME })

/** «oggi 08:10», «ieri 18:02» oppure la data intera. */
export function searchWhen(iso: string, now = new Date()): string {
  const d = serverDate(iso)
  if (Number.isNaN(d.getTime())) return iso
  const time = d.toLocaleTimeString("it-IT", {
    timeZone: ROME,
    hour: "2-digit",
    minute: "2-digit",
  })
  if (day(d) === day(now)) return `oggi ${time}`
  if (day(d) === day(new Date(now.getTime() - 86_400_000)))
    return `ieri ${time}`
  return formatDateTime(iso)
}

export default function SearchSummary({ run }: { run?: SearchRun | null }) {
  if (!run?.status)
    return <>La ricerca parte anche da sola una volta al giorno.</>
  const live = !isFinishedRun(run)
  const at = run.finished_at ?? run.started_at
  const parts = [
    live
      ? "Ricerca in corso"
      : `Ultima ricerca${at ? `: ${searchWhen(at)}` : ""}`,
    `${run.collected ?? 0} raccolti`,
    `${run.new ?? 0} nuovi`,
    ...(live ? [] : [`${run.above_threshold ?? 0} sopra soglia`]),
  ]
  return (
    <span data-testid="riepilogo-ricerca">
      {parts.join(" · ")}
      {(run.errors ?? []).map((e) => (
        <span key={e} className="block text-warning">
          {e}
        </span>
      ))}
      {(run.notes ?? []).map((n) => (
        <span
          key={n}
          className="block text-muted-foreground"
          data-testid="nota-ricerca"
        >
          {n}
        </span>
      ))}
    </span>
  )
}
