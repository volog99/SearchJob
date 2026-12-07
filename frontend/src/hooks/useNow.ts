import { useEffect, useState } from "react"

/** L'ora di adesso, aggiornata ogni `everyMs`: un conto alla rovescia non resta fermo tra un render e l'altro. */
export function useNow(everyMs = 60_000): Date {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), everyMs)
    return () => clearInterval(t)
  }, [everyMs])
  return now
}
