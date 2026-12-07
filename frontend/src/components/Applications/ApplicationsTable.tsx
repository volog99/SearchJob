// Elenco delle candidature (prototipo `P.candidature`, R8b): colonna sinistra della pagina a due colonne. Annuncio,
// Stato, Prossimo passo, Inviata, Canale; la riga scelta è evidenziata e le frecce su/giù la spostano.
// Un clic sulla riga, o Invio, la apre a destra: l'elenco non perde il posto.

import { FileText, Mail, UserRound } from "lucide-react"
import { type KeyboardEvent, useEffect, useRef } from "react"
import type { ApplicationOut } from "@/client"
import StatusBadge from "@/components/Common/StatusBadge"
import { Badge } from "@/components/ui/badge"
import { formatDate } from "@/lib/dates"
import { cn } from "@/lib/utils"
import { outsideChannelLabel } from "./eventLog"
import { nextStepLines } from "./nextStep"
import { outcomeWord } from "./outcome"

const CHANNEL: Record<string, [typeof Mail, string]> = {
  email: [Mail, "Posta"],
  form: [FileText, "Modulo"],
}

export function channelOf(app: ApplicationOut): [typeof Mail, string] {
  const channel = app.channel ?? ""
  return app.self_reported
    ? [UserRound, outsideChannelLabel(channel)]
    : (CHANNEL[channel] ?? [Mail, channel || "—"])
}

const HEAD = "h-9 px-3 text-left text-xs font-medium text-muted-foreground"

export default function ApplicationsTable({
  apps,
  selectedId,
  onSelect,
  footer,
}: {
  apps: ApplicationOut[]
  selectedId: string | null
  onSelect: (id: string) => void
  footer?: React.ReactNode
}) {
  const body = useRef<HTMLTableSectionElement>(null)
  // la riga scelta resta in vista quando cambia con la tastiera o da fuori (notifica, link)
  useEffect(() => {
    if (!selectedId) return
    const row = body.current?.querySelector<HTMLElement>(
      `[data-id="${selectedId}"]`,
    )
    row?.scrollIntoView?.({ block: "nearest" })
  }, [selectedId])

  const move = (e: KeyboardEvent, id: string) => {
    const keys = ["ArrowDown", "ArrowUp", "Home", "End"]
    if (!keys.includes(e.key)) return
    const i = apps.findIndex((a) => a.id === id)
    const next =
      e.key === "ArrowDown"
        ? Math.min(i + 1, apps.length - 1)
        : e.key === "ArrowUp"
          ? Math.max(i - 1, 0)
          : e.key === "Home"
            ? 0
            : apps.length - 1
    e.preventDefault()
    const target = apps[next]
    if (!target) return
    onSelect(target.id)
    body.current
      ?.querySelector<HTMLElement>(`[data-id="${target.id}"] button`)
      ?.focus()
  }

  return (
    <section
      aria-label="Elenco delle candidature"
      className="flex min-h-0 flex-col overflow-hidden rounded-[10px] border bg-card max-lg:max-h-[50dvh]"
      data-testid="vista-elenco"
    >
      <div className="min-h-0 flex-1 overflow-y-auto">
        <table className="w-full table-fixed text-sm">
          <thead className="sticky top-0 z-[1] bg-card">
            <tr className="border-b">
              <th className={HEAD}>Annuncio</th>
              <th className={cn(HEAD, "w-[124px]")}>Stato</th>
              <th className={cn(HEAD, "w-[180px]")}>Prossimo passo</th>
              <th className={cn(HEAD, "w-[104px] text-right")}>Inviata</th>
              <th className={cn(HEAD, "w-[96px]")}>Canale</th>
            </tr>
          </thead>
          <tbody ref={body}>
            {apps.map((a) => {
              const on = a.id === selectedId
              const [Icon, label] = channelOf(a)
              const step = nextStepLines(a)
              return (
                <tr
                  key={a.id}
                  data-id={a.id}
                  aria-current={on ? "true" : undefined}
                  onClick={() => onSelect(a.id)}
                  className={cn(
                    "scroll-mt-9 cursor-pointer border-b border-row-divider align-top last:border-0 hover:bg-surface-2",
                    on && "bg-surface-2",
                  )}
                >
                  <td
                    className={cn(
                      "relative min-w-0 px-3 py-2",
                      on &&
                        "before:absolute before:inset-y-0 before:left-0 before:w-[3px] before:bg-primary",
                    )}
                  >
                    <button
                      type="button"
                      onKeyDown={(e) => move(e, a.id)}
                      className="flex max-w-full items-center gap-2 text-left font-medium focus-visible:outline-none focus-visible:underline"
                    >
                      <span className="truncate">{a.title ?? "Annuncio"}</span>
                      {a.kind === "spontaneous" && (
                        <Badge tone="ai" className="text-[11px]">
                          Spontanea
                        </Badge>
                      )}
                    </button>
                    <div className="truncate text-[13px] text-muted-foreground">
                      {a.company ?? "Azienda non indicata"}
                    </div>
                  </td>
                  <td className="px-3 py-2">
                    <StatusBadge
                      status={a.status}
                      selfReported={a.self_reported}
                      className="h-auto whitespace-normal py-0.5 text-left leading-4"
                    />
                    {outcomeWord(a.outcome) && (
                      <span
                        className={cn(
                          "mt-1 block text-xs",
                          a.outcome === "incerto"
                            ? "font-semibold text-warning"
                            : "text-muted-foreground",
                        )}
                      >
                        {outcomeWord(a.outcome)}
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2">
                    <div className="line-clamp-2 text-[13px] leading-snug">
                      <span
                        className={cn(
                          "font-mono",
                          step.urgent
                            ? "font-semibold text-foreground"
                            : "text-foreground-secondary",
                        )}
                      >
                        {step.when}
                      </span>
                      <span className="text-muted-foreground">
                        {" · "}
                        {step.what}
                      </span>
                    </div>
                  </td>
                  <td className="px-3 py-2 text-right font-mono text-[13px] whitespace-nowrap tabular-nums text-foreground-secondary">
                    {a.sent_at ? formatDate(a.sent_at) : "—"}
                  </td>
                  <td className="px-3 py-2 text-[13px] text-foreground-secondary">
                    <span className="flex items-center gap-1.5">
                      <Icon
                        className="size-4 shrink-0 text-muted-foreground"
                        aria-hidden="true"
                      />
                      <span className="whitespace-nowrap">{label}</span>
                    </span>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <footer className="flex h-10 shrink-0 items-center gap-3 border-t px-3 text-[13px] text-muted-foreground">
        <span>{apps.length} in questa vista</span>
        <span className="flex-1" />
        {footer}
      </footer>
    </section>
  )
}
