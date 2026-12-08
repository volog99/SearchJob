// Il controllo «non sono un robot» dell'indagine si annuncia in tutta l'app: la finestra del browser aspetta solo
// 3 minuti. La fonte è l'attività in corso, già riletta per la barra di stato: nessuna richiesta in più.
import { useEffect } from "react"
import { toast } from "sonner"

import type { TaskOut } from "@/client"
import { siteName } from "@/components/Jobs/Inquiry/inquiryText"

/** La fase scritta da `inquiry/handoff.py` mentre aspetta (contratto: `test_handoff.py`). */
const WAITING = /^Aspetto il tuo controllo su (\S+)$/

export function useHandoffWarning(running: TaskOut[]) {
  // una sola finestra in attesa in tutto il processo: basta il primo
  const site = running
    .filter((t) => t.kind === "inquiry.run")
    .map((t) => WAITING.exec(t.detail ?? "")?.[1])
    .find(Boolean)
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
