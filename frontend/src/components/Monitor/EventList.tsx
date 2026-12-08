// Gruppi per attività, i più recenti in basso. Lo scorrimento automatico si ferma se si è andati in su.
import { ArrowDown } from "lucide-react"
import { useLayoutEffect, useRef, useState } from "react"

import { Button } from "@/components/ui/button"
import { formatTime } from "@/hooks/useSaveStatus"
import EventRow, { elapsed, StatusMark } from "./EventRow"
import {
  type Filter,
  type Group,
  matches,
  statusOf,
  visibleRows,
} from "./model"
import { formatSeconds, groupTitle, type RoleLabels } from "./phrases"

const EMPTY_TEXT: Record<Filter, string> = {
  tutto: "Ancora nessun evento. Compaiono qui mentre SearchJob lavora.",
  ai: "Nessuna chiamata all'AI.",
  fonti: "Nessuna lettura di fonti.",
  errori: "Nessun errore.",
}

function GroupHead({
  group,
  now,
  roles,
}: {
  group: Group
  now: number
  roles: RoleLabels
}) {
  const head = group.head
  const seconds =
    head?.event.type === "attivita" && head.event.seconds != null
      ? formatSeconds(head.event.seconds)
      : head
        ? elapsed(head, now)
        : null
  return (
    <h2 className="grid min-h-8 grid-cols-[44px_minmax(0,1fr)_auto] items-center gap-2 font-semibold">
      <span className="font-mono text-xs text-muted-foreground">
        {formatTime(new Date(group.at))}
      </span>
      <span className="min-w-0 break-words">{groupTitle(group, roles)}</span>
      <span className="flex items-center gap-2">
        {head && <StatusMark status={statusOf(head.event)} />}
        {seconds && (
          <span className="font-mono text-xs text-muted-foreground">
            {seconds}
          </span>
        )}
      </span>
    </h2>
  )
}

export default function EventList({
  groups,
  filter,
  now,
  roles,
}: {
  groups: Group[]
  filter: Filter
  now: number
  roles: RoleLabels
}) {
  const box = useRef<HTMLDivElement>(null)
  const [stick, setStick] = useState(true)
  const shown = groups.filter((g) => matches(g, filter))
  const toBottom = () => {
    const el = box.current
    if (el) el.scrollTop = el.scrollHeight
  }
  // biome-ignore lint/correctness/useExhaustiveDependencies: si scorre quando cambiano le righe o il filtro
  useLayoutEffect(() => {
    if (stick) toBottom()
  }, [groups, filter])
  return (
    <div className="relative min-h-0 flex-1">
      <div
        ref={box}
        data-testid="monitor-elenco"
        className="h-full overflow-y-auto px-3 py-2 text-[13px]"
        onScroll={(e) => {
          const el = e.currentTarget
          setStick(el.scrollHeight - el.scrollTop - el.clientHeight < 8)
        }}
      >
        {shown.length === 0 && (
          <p className="text-muted-foreground">{EMPTY_TEXT[filter]}</p>
        )}
        {shown.map((g) => (
          <section key={g.id} data-testid="monitor-gruppo" className="pb-3">
            <GroupHead group={g} now={now} roles={roles} />
            <ul className="pl-4">
              {visibleRows(g, filter).map((r) => (
                <EventRow key={r.id} row={r} now={now} roles={roles} />
              ))}
            </ul>
          </section>
        ))}
      </div>
      {!stick && (
        <Button
          size="sm"
          variant="secondary"
          className="absolute right-3 bottom-2"
          onClick={() => {
            setStick(true)
            toBottom()
          }}
        >
          <ArrowDown aria-hidden />
          Vai in fondo
        </Button>
      )}
    </div>
  )
}
