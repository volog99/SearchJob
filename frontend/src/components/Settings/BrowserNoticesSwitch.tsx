// Permesso delle notifiche del browser (T5): si chiede solo con un clic, mai all'apertura della pagina.
import { useState } from "react"

import { Button } from "@/components/ui/button"
import { browserPermission, type Permission } from "../Notices/browserNotices"

export const PERMISSION_TEXT: Record<Permission, string> = {
  granted: "Notifiche del browser attive: arrivano con la pagina aperta.",
  denied:
    "Il browser le ha bloccate: riattivale dalle impostazioni del sito (il lucchetto accanto all'indirizzo).",
  default: "Le notifiche del browser servono un tuo permesso.",
  unsupported: "Questo browser non mostra notifiche.",
}

export function BrowserNoticesSwitch() {
  const [state, setState] = useState<Permission>(browserPermission)
  const ask = async () => {
    try {
      setState(await window.Notification.requestPermission())
    } catch {
      setState(browserPermission())
    }
  }
  return (
    <div
      className="flex flex-wrap items-center gap-2 text-sm"
      data-testid="notifiche-browser"
    >
      <span className="text-muted-foreground">{PERMISSION_TEXT[state]}</span>
      {state === "default" && (
        <Button size="sm" variant="outline" onClick={ask}>
          Attiva le notifiche del browser
        </Button>
      )}
    </div>
  )
}
