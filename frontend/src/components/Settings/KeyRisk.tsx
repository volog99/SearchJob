// Rischio accettato dall'utente, scritto accanto alla chiave (come per i portali dai termini severi).
const KEY_RISK: Record<string, string> = {
  // decisione del 07/12/2026: le recensioni di Places si tengono 30 giorni con l'indagine
  google_places:
    "Le condizioni di Google vietano di conservare le recensioni: rischio sulla tua chiave",
}

export default function KeyRisk({ service }: { service: string }) {
  const text = KEY_RISK[service]
  return text ? <p className="text-sm text-muted-foreground">{text}</p> : null
}
