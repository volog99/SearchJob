// «Le mie azioni di oggi» (spec ridisegno R2, F17, C127): ogni azione che si può annullare, dalla più recente.
// Solo disegno: un errore resta sulla riga dell'azione a cui appartiene.
import { X } from "lucide-react"

import type { UserActionOut } from "@/client"
import { Button } from "@/components/ui/button"
import { formatTime } from "@/hooks/useSaveStatus"

export function MyActionsList({
  actions,
  onUndo,
  onClose,
  pendingId = null,
  errors = {},
}: {
  actions: UserActionOut[]
  onUndo: (id: string) => void
  onClose?: () => void
  pendingId?: string | null
  errors?: Record<string, string>
}) {
  const open = actions.filter((a) => !a.undone).length
  return (
    <div className="flex flex-col" data-testid="le-mie-azioni">
      <div className="flex items-start gap-3 border-b px-4 py-3">
        <div className="min-w-0 flex-1">
          <h2 className="text-[15px] font-semibold">Le mie azioni di oggi</h2>
          <p className="text-muted-foreground text-xs">
            Ogni azione che si può annullare, dalla più recente
          </p>
        </div>
        {onClose && (
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label="Chiudi"
            onClick={onClose}
          >
            <X aria-hidden="true" />
          </Button>
        )}
      </div>
      {actions.length === 0 ? (
        <p className="text-muted-foreground px-4 py-3 text-sm">
          Nessuna azione da annullare, per ora. Quando salvi un annuncio o cambi
          qualcosa che si può togliere, la trovi qui.
        </p>
      ) : (
        <ul className="max-h-[calc(100vh-14rem)] overflow-y-auto">
          {actions.map((a) => (
            <li key={a.id} className="flex items-start gap-3 px-4 py-2">
              <span className="text-muted-foreground w-11 shrink-0 pt-0.5 font-mono text-xs tabular-nums">
                {formatTime(new Date(a.created_at))}
              </span>
              <div className="min-w-0 flex-1">
                <p
                  className={
                    a.undone ? "text-muted-foreground text-sm" : "text-sm"
                  }
                >
                  {a.label}
                </p>
                {errors[a.id] && (
                  <p role="alert" className="text-destructive mt-0.5 text-xs">
                    {errors[a.id]}
                  </p>
                )}
              </div>
              {a.undone ? (
                <span className="text-muted-foreground shrink-0 pt-0.5 text-xs">
                  Annullata
                </span>
              ) : (
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={`Annulla: ${a.label}`}
                  disabled={pendingId !== null}
                  pending={pendingId === a.id}
                  onClick={() => onUndo(a.id)}
                >
                  Annulla
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
      <p className="text-muted-foreground border-t px-4 py-2 text-xs">
        {open
          ? `${open} ${open === 1 ? "azione si può annullare" : "azioni si possono annullare"}`
          : "Niente da annullare"}
      </p>
    </div>
  )
}
