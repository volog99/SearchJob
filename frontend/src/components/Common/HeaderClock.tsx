// Data e ora nell'intestazione (spec ridisegno R2): «Giovedì 3 dicembre 2026 · 10:42», ora di Roma, aggiornata
// allo scattare del minuto. Il lettore di schermo non la annuncia a ogni minuto: `<time>` senza regione viva.
import { useEffect, useState } from "react"

import { dateAndTime, isoMinute, msToNextMinute } from "@/lib/dateWords"

export default function HeaderClock() {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>
    const schedule = () => {
      timer = setTimeout(() => {
        setNow(new Date())
        schedule()
      }, msToNextMinute(new Date()))
    }
    schedule()
    return () => clearTimeout(timer)
  }, [])
  return (
    <time
      dateTime={isoMinute(now)}
      data-testid="data-e-ora"
      className="text-muted-foreground ml-auto mr-2 whitespace-nowrap text-sm tabular-nums max-lg:hidden"
    >
      {dateAndTime(now)}
    </time>
  )
}
