// Azioni delle Preferenze (piano M6): stato del salvataggio automatico, «Annulla modifiche»
// (secondaria, spenta se non c'è nulla da annullare) e «Azzera tutto» (discreta).
import SaveStatus from "@/components/Common/SaveStatus"
import { Button } from "@/components/ui/button"
import type { SaveState } from "@/hooks/autosave"

export default function PrefsActions({
  state,
  dirty,
  blocked = false,
  onRetry,
  onDiscard,
  onReset,
}: {
  state: SaveState
  dirty: boolean
  blocked?: boolean
  onRetry: () => void
  onDiscard: () => void
  onReset: () => void
}) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <SaveStatus state={state} onRetry={onRetry} blocked={blocked} />
      <Button
        variant="secondary"
        size="sm"
        disabled={!dirty}
        onClick={onDiscard}
      >
        Annulla modifiche
      </Button>
      <Button variant="ghost" size="sm" onClick={onReset}>
        Azzera tutto
      </Button>
    </div>
  )
}
