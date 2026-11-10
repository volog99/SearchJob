// Striscia «senza connessione» (spec 2026-11-10 §4): sotto l'intestazione, in colore attenzione, con il conto
// alla rovescia e «Riprova ora». I dati già caricati restano visibili sotto.
import { WifiOff } from "lucide-react"

import { Button } from "@/components/ui/button"
import { useOnline } from "@/hooks/useOnline"

export default function OfflineBanner() {
  const { online, retryIn, retryNow } = useOnline()
  if (online) return null
  return (
    <div
      role="alert"
      data-slot="offline-banner"
      className="bg-warning-soft text-warning flex min-h-9 items-center gap-3 border-b px-4 py-1 text-[13px] animate-fade-in"
    >
      <WifiOff className="size-4 shrink-0" aria-hidden="true" />
      <span className="min-w-0 flex-1">
        Senza connessione al server. Riprovo tra{" "}
        <span className="font-mono tabular-nums">{retryIn} s</span>…
      </span>
      <Button
        size="sm"
        variant="outline"
        className="h-7 shrink-0"
        onClick={() => void retryNow()}
      >
        Riprova ora
      </Button>
    </div>
  )
}
