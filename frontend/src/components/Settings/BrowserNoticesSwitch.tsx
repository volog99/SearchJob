// Permesso delle notifiche del browser (T5): si chiede solo con un clic, mai all'apertura della pagina.
import { Button } from "@/components/ui/button"
import { browserPermission, type Permission } from "../Notices/browserNotices"

export const PERMISSION_TEXT: Record<Permission, string> = {
  granted: "Notifiche del browser attive: arrivano con la pagina aperta.",
  denied:
    "Il browser le ha bloccate: riattivale dalle impostazioni del sito (l'icona a sinistra dell'indirizzo).",
  default: "Per le notifiche del browser serve il tuo permesso.",
  unsupported: "Questo browser non mostra notifiche.",
}

/** Stato del permesso con il pulsante che lo chiede; l'`id` lo richiamano gli interruttori della colonna Browser. */
export function BrowserNoticesSwitch({
  id,
  state,
  onChange,
}: {
  id: string
  state: Permission
  onChange: (next: Permission) => void
}) {
  const ask = async () => {
    try {
      onChange(await window.Notification.requestPermission())
    } catch {
      onChange(browserPermission())
    }
  }
  return (
    <div
      className="flex flex-wrap items-center gap-2 text-sm"
      data-testid="notifiche-browser"
    >
      <span id={id} className="text-muted-foreground">
        {PERMISSION_TEXT[state]}
      </span>
      {state === "default" && (
        <Button size="sm" variant="outline" onClick={ask}>
          Attiva le notifiche del browser
        </Button>
      )}
    </div>
  )
}
