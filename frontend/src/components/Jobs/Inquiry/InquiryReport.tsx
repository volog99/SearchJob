// Giudizio, allarmi, sezioni e prove (spec indagine §8, punti 3, 4 e 6). Sito e data vengono dalle prove.
import { TriangleAlert } from "lucide-react"

import type { Evidence, InquiryOut, Report } from "@/client"
import { Badge } from "@/components/ui/badge"
import {
  ALARM_LABELS,
  MATCH_LABELS,
  siteName,
  sourceLabel,
  webUrl,
} from "./inquiryText"

const SECTIONS = [
  ["dipendenti", "Dipendenti"],
  ["clienti", "Clienti"],
  ["notizie", "Notizie e inchieste"],
  ["community", "Community"],
  ["ufficiali", "Dati ufficiali"],
] as const

function SourceLink({ item }: { item: Evidence }) {
  const label = sourceLabel(item.site, item.published_at)
  const url = webUrl(item.url)
  return url ? (
    <a
      href={url}
      target="_blank"
      rel="noreferrer"
      className="text-xs text-info underline"
    >
      {label}
    </a>
  ) : (
    <span className="text-xs text-muted-foreground">{label}</span>
  )
}

function Sources({ ids, evidence }: { ids: number[]; evidence: Evidence[] }) {
  return (
    <span className="ml-1 inline-flex flex-wrap gap-x-2">
      {evidence
        .filter((e) => ids.includes(e.n ?? 0))
        .map((e) => (
          <SourceLink key={e.n} item={e} />
        ))}
    </span>
  )
}

/** Voto medio per sito, dalle prove della sezione che lo hanno. */
function ratings(evidence: Evidence[]): string[] {
  const bySite = new Map<string, number[]>()
  for (const e of evidence) {
    if (e.rating == null) continue
    const name = siteName(e.site)
    bySite.set(name, [...(bySite.get(name) ?? []), e.rating])
  }
  return [...bySite].map(([name, all]) => {
    const mean = all.reduce((a, b) => a + b, 0) / all.length
    return `${name}: voto ${mean.toLocaleString("it-IT", { maximumFractionDigits: 1 })}/5`
  })
}

export function Alarms({
  report,
  evidence,
}: {
  report: Report
  evidence: Evidence[]
}) {
  // prima i confermati, poi le segnalazioni isolate
  const alarms = [...(report.allarmi ?? [])].sort(
    (a, b) => Number(a.isolata ?? false) - Number(b.isolata ?? false),
  )
  if (!alarms.length) return null
  return (
    <section aria-labelledby="allarmi" className="flex flex-col gap-2">
      <h3 id="allarmi" className="text-sm font-semibold">
        Allarmi
      </h3>
      <ul className="flex flex-col gap-2 text-sm">
        {alarms.map((a) => (
          <li key={a.frase} className="flex items-start gap-2">
            <TriangleAlert
              aria-hidden="true"
              className={`mt-0.5 size-4 shrink-0 ${a.isolata ? "text-muted-foreground" : "text-destructive"}`}
            />
            <div className="min-w-0">
              <Badge tone={a.isolata ? "neutral" : "destructive"}>
                {ALARM_LABELS[a.tipo]}
              </Badge>{" "}
              {a.frase}
              {a.isolata && (
                <span className="text-xs text-muted-foreground">
                  {" "}
                  (segnalazione isolata)
                </span>
              )}
              <Sources ids={a.fonti} evidence={evidence} />
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}

export function Judgement({
  report,
  evidence,
}: {
  report: Report
  evidence: Evidence[]
}) {
  const removed = report.tolte ?? 0
  return (
    <section aria-labelledby="giudizio" className="flex flex-col gap-2">
      <h3 id="giudizio" className="text-sm font-semibold">
        Giudizio
      </h3>
      {report.giudizio?.length ? (
        <ul className="flex flex-col gap-1 text-sm">
          {report.giudizio.map((s) => (
            <li key={s.frase}>
              {s.frase}
              <Sources ids={s.fonti} evidence={evidence} />
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted-foreground">
          Online si trova poco su questo soggetto.
        </p>
      )}
      {removed > 0 && (
        <p className="text-xs text-muted-foreground">
          {removed === 1
            ? "1 frase tolta perché la fonte non la conferma"
            : `${removed} frasi tolte perché la fonte non le conferma`}
        </p>
      )}
    </section>
  )
}

export function Sections({ data }: { data: InquiryOut }) {
  const evidence = data.evidence ?? []
  return (
    <div className="flex flex-col divide-y rounded-md border">
      {SECTIONS.map(([key, title]) => {
        const sentences = data.report?.sezioni?.[key] ?? []
        const votes = ratings(evidence.filter((e) => e.category === key))
        if (!sentences.length && !votes.length) return null
        return (
          <details key={key} className="px-3 py-2">
            <summary className="cursor-pointer text-sm font-semibold">
              {title}
            </summary>
            <div className="flex flex-col gap-1 pt-2 text-sm">
              {votes.map((v) => (
                <p key={v} className="text-xs text-muted-foreground">
                  {v}
                </p>
              ))}
              {sentences.map((s) => (
                <p key={s.frase}>
                  {s.frase}
                  <Sources ids={s.fonti} evidence={evidence} />
                </p>
              ))}
            </div>
          </details>
        )
      })}
    </div>
  )
}

export function EvidenceList({
  evidence,
  open,
}: {
  evidence: Evidence[]
  open: boolean // senza un giudizio le prove sono ciò che c'è da leggere
}) {
  if (!evidence.length) return null
  return (
    <details open={open}>
      <summary className="cursor-pointer text-sm font-semibold">
        Prove ({evidence.length})
      </summary>
      <ul className="flex flex-col gap-2 pt-2 text-sm">
        {evidence.map((e) => (
          <li key={e.n} className="flex flex-col gap-0.5 break-words">
            <span>{e.excerpt}</span>
            <span className="text-xs text-muted-foreground">
              <SourceLink item={e} /> · {MATCH_LABELS[e.match ?? "incerta"]}
            </span>
          </li>
        ))}
      </ul>
    </details>
  )
}
