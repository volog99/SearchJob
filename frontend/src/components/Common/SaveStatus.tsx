// Stato del salvataggio automatico (useAutosave): «Salvataggio…», «Salvato ✓», errore con «Riprova».
import { Button } from "@/components/ui/button"
import type { SaveState } from "@/hooks/autosave"

export default function SaveStatus({
  state,
  onRetry,
  blocked = false,
}: {
  state: SaveState
  onRetry: () => void
  blocked?: boolean // es. minimo oltre il massimo: si salva quando torna valido
}) {
  return (
    <output
      aria-live="polite"
      data-testid="stato-salvataggio"
      className="flex min-h-9 items-center gap-2 text-sm text-muted-foreground"
    >
      {blocked
        ? "Non salvato: correggi il campo segnato"
        : state === "saving"
          ? "Salvataggio…"
          : state === "saved"
            ? "Salvato ✓"
            : state === "idle"
              ? "Si salva da solo"
              : null}
      {!blocked && state === "error" && (
        <>
          <span className="text-destructive">Non salvato</span>
          <Button size="sm" variant="outline" onClick={onRetry}>
            Riprova
          </Button>
        </>
      )}
    </output>
  )
}
