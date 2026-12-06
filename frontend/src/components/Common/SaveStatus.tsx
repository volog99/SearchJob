// Stato del salvataggio automatico (useAutosave): «Salvataggio…», «Salvato alle 14:32», «Non salvato · Riprova».
// Segna lo stato anche per la barra di stato in basso (useSaveStatus).
import { useEffect } from "react"

import SaveIndicator from "@/components/Common/SaveIndicator"
import type { SaveState } from "@/hooks/autosave"
import { useSaveStatus } from "@/hooks/useSaveStatus"

export default function SaveStatus({
  state,
  onRetry,
  onUndo,
  blocked = false,
}: {
  state: SaveState
  onRetry: () => void
  /** «Ultima modifica · Annulla»: se c'è, dopo il salvataggio compare «Annulla». */
  onUndo?: () => void
  blocked?: boolean // es. minimo oltre il massimo: si salva quando torna valido
}) {
  const { savedAt, mark } = useSaveStatus()
  useEffect(() => {
    if (!blocked) mark(state)
  }, [state, blocked, mark])
  if (blocked)
    return (
      <output
        aria-live="polite"
        data-testid="stato-salvataggio"
        className="inline-flex min-h-8 items-center text-[13px] text-muted-foreground"
      >
        Non salvato: correggi il campo segnato
      </output>
    )
  return (
    <SaveIndicator
      status={state}
      savedAt={savedAt}
      onRetry={onRetry}
      onUndo={onUndo}
    >
      Si salva da solo
    </SaveIndicator>
  )
}
