// Intestazione dell'Assistente: a destra resta libero lo spazio della X del pannello (pr-10), così
// «Nuova conversazione» non finisce sotto il pulsante di chiusura.
import { Button } from "@/components/ui/button"

export default function ChatHeader({
  canEditApp,
  dev,
  onDev,
  onNew,
}: {
  canEditApp: boolean
  dev: boolean
  onDev: () => void
  onNew: () => void
}) {
  return (
    <div className="flex items-center justify-between gap-2 pr-10 touch:pr-12">
      <h2 className="font-semibold">Assistente</h2>
      {canEditApp && (
        <Button
          variant="ghost"
          size="sm"
          className="whitespace-nowrap"
          onClick={onDev}
        >
          {dev ? "Torna alla chat" : "Modifica l'app"}
        </Button>
      )}
      <Button
        variant="ghost"
        size="sm"
        className="whitespace-nowrap"
        onClick={onNew}
      >
        Nuova conversazione
      </Button>
    </div>
  )
}
