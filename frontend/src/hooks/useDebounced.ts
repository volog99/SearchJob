// Valore che segue l'originale solo dopo `ms` senza cambi: una richiesta per pausa, non per tasto (P5).
import { useEffect, useState } from "react"

export function useDebounced<T>(value: T, ms = 250): T {
  const [settled, setSettled] = useState(value)
  useEffect(() => {
    const id = setTimeout(() => setSettled(value), ms)
    return () => clearTimeout(id)
  }, [value, ms])
  return settled
}
