/** Avviso dell'abbonamento Claude (termini in docs/riuso/2026-11-10-termini-abbonamento.md). */
export default function SubscriptionNotice({
  terms,
  unavailable = false,
}: {
  terms?: string | null
  unavailable?: boolean
}) {
  const link = terms && (
    <a href={terms} target="_blank" rel="noreferrer" className="underline">
      Termini d'uso
    </a>
  )
  if (unavailable)
    return (
      <div
        className="flex flex-col gap-1 rounded-md border p-2 text-xs text-muted-foreground"
        data-testid="abbonamento-non-disponibile"
      >
        <span>Non disponibile: termini d'uso incerti.</span>
        {link}
      </div>
    )
  return (
    <div
      className="flex flex-col gap-1 rounded-md border border-amber-300 p-2 text-xs text-amber-800 dark:text-amber-300"
      data-testid="avviso-abbonamento"
    >
      <span>
        Apri un terminale ed esegui <code>claude</code>, poi accedi con il tuo
        abbonamento.
      </span>
      <span>
        Usa il tuo abbonamento Claude solo per te; i limiti sono quelli del tuo
        piano; Anthropic può cambiare i termini.
      </span>
      {link}
    </div>
  )
}
