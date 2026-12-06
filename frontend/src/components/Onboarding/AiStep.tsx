// Primo avvio, passo «Come usare l'AI» (C33, F41): le tre vie con la consigliata dalla memoria del PC, poi il modulo
// per collegarla. Le schede spiegano; il collegamento vero lo fa il modulo delle chiavi sotto.
import { useQuery } from "@tanstack/react-query"
import { Cpu } from "lucide-react"

import { ProfilesService } from "@/client"
import KeysSection from "@/components/Settings/KeysSection"
import { Button } from "@/components/ui/button"
import { K } from "@/lib/queryKeys"

type Way = "chiave" | "piccolo" | "locale"

const CARDS: {
  id: "chiave" | "locale" | "abbonamento"
  title: string
  text: string
  tech: string
}[] = [
  {
    id: "chiave",
    title: "Chiave a consumo",
    text: "Circa 2 € al mese per una ricerca come la tua. La paghi tu al fornitore, con la tua carta: SearchJob non la vede. Scegli tu il tetto al mese.",
    tech: "Anthropic oppure OpenRouter",
  },
  {
    id: "locale",
    title: "Gratis sul tuo PC",
    text: "Niente costi e i testi non escono dal PC. Più lento di una chiave, e serve un PC con memoria a sufficienza.",
    tech: "Ollama",
  },
  {
    id: "abbonamento",
    title: "Un abbonamento che hai già",
    text: "Se paghi già un abbonamento a Claude: accedi nel browser, nessun costo in più.",
    tech: "Claude Pro o Max",
  },
]

/** Quale scheda si consiglia: la via che dice l'analisi della memoria, la chiave se non si legge. */
export function recommended(way: Way | undefined): "chiave" | "locale" {
  return way === "locale" || way === "piccolo" ? "locale" : "chiave"
}

export default function AiStep({
  checking,
  onNext,
  onBack,
}: {
  checking: boolean
  onNext: () => void
  onBack: (() => void) | null
}) {
  const advice = useQuery({
    queryKey: [K.aiAdvice],
    queryFn: () => ProfilesService.aiAdvice().then((r) => r.data),
    staleTime: Number.POSITIVE_INFINITY,
    retry: false,
  })
  const best = recommended(advice.data?.way)
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-foreground-secondary">
        Per leggere il resto del CV, dare un punteggio agli annunci e scrivere
        CV e lettere serve un'AI. Senza, la ricerca raccoglie e filtra gli
        annunci, ordinati per data e distanza, senza punteggi.
      </p>
      {advice.data && (
        <div
          data-testid="consiglio-ai"
          className="flex gap-3 rounded-lg border p-3 text-sm text-foreground-secondary"
        >
          <Cpu className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          <span>{advice.data.text}</span>
        </div>
      )}
      <ul className="flex flex-col gap-2" aria-label="Come usare l'AI">
        {CARDS.map((c) => (
          <li
            key={c.id}
            className="flex flex-col gap-1 rounded-lg border p-3"
            data-testid={`via-${c.id}`}
          >
            <span className="font-semibold">
              {c.title}
              {c.id === best && advice.data ? " · consigliata" : ""}
            </span>
            <span className="text-sm text-foreground-secondary">{c.text}</span>
            <span className="text-sm text-muted-foreground">{c.tech}</span>
          </li>
        ))}
      </ul>
      <KeysSection only="ai" />
      <p className="text-xs text-muted-foreground">
        Senza AI: annunci ordinati per data e distanza, niente punteggi finché
        non la scegli in Impostazioni › Intelligenza artificiale.
      </p>
      <div className="flex flex-wrap gap-2">
        {onBack && (
          <Button variant="ghost" onClick={onBack}>
            Indietro
          </Button>
        )}
        <span className="flex-1" />
        <Button variant="ghost" onClick={onNext} disabled={checking}>
          Continua senza AI
        </Button>
        <Button onClick={onNext} disabled={checking}>
          Continua
        </Button>
      </div>
    </div>
  )
}
