// Il controllo «non sono un robot» dell'indagine si annuncia in tutta l'app: la finestra del browser aspetta solo
// 3 minuti. La fonte è l'attività in corso, già riletta per la barra di stato: nessuna richiesta in più.
import { useEffect, useSyncExternalStore } from "react"
import { toast } from "sonner"

import type { TaskOut } from "@/client"
import { siteName } from "@/components/Jobs/Inquiry/inquiryText"

/** La fase scritta da `inquiry/handoff.py` mentre aspetta (contratto: `test_handoff.py`). */
const WAITING = /^Aspetto il tuo controllo su (\S+)$/

// Il sito il cui avviso è già sullo schermo, nella finestra dell'indagine aperta.
let inPage: string | undefined
const listeners = new Set<() => void>()
const setInPage = (site: string | undefined) => {
  inPage = site
  for (const l of listeners) l()
}
const subscribe = (l: () => void) => {
  listeners.add(l)
  return () => {
    listeners.delete(l)
  }
}

/** Chi mostra già l'avviso di un sito lo dice qui: l'avviso volante non si aggiunge. */
export function useShownInPage(site: string | undefined) {
  useEffect(() => {
    if (!site) return
    setInPage(site)
    return () => setInPage(undefined)
  }, [site])
}

export function useHandoffWarning(running: TaskOut[]) {
  const shownInPage = useSyncExternalStore(subscribe, () => inPage)
  // una sola finestra in attesa in tutto il processo: basta il primo
  const waiting = running
    .filter((t) => t.kind === "inquiry.run")
    .map((t) => WAITING.exec(t.detail ?? "")?.[1])
    .find(Boolean)
  const site = waiting === shownInPage ? undefined : waiting
  useEffect(() => {
    if (!site) return
    const id = `controllo-${site}`
    toast.warning(
      `${siteName(site)} chiede un controllo: risolvilo entro 3 minuti nella finestra del browser.`,
      { id, duration: Number.POSITIVE_INFINITY },
    )
    return () => {
      toast.dismiss(id)
    }
  }, [site])
}
