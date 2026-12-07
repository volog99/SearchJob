// La domanda che ferma l'apprendimento: testo del backend, spiegazione e pulsanti secondo il tipo di domanda.
import { useQueryClient } from "@tanstack/react-query"
import { useEffect, useRef } from "react"

import { Button } from "@/components/ui/button"
import { K } from "@/lib/queryKeys"
import {
  answersFor,
  fullAddress,
  type QuestionKind,
  questionKind,
} from "./learnState"
import type { Learning } from "./useSiteLearning"

const WHY: Partial<Record<QuestionKind, string>> = {
  login:
    "Si è aperta una finestra del browser: accedi lì. Mi accorgo da solo quando l'accesso riesce e riprendo. La password la scrivi tu: non la leggo e non va mai all'AI.",
  captcha:
    "Il sito chiede un CAPTCHA. Risolvilo tu nella finestra: io non lo faccio, per scelta. Aggirarli viola le condizioni dei siti e può far bloccare il tuo account o il tuo indirizzo. Mi accorgo da solo quando è fatto.",
  vault:
    "Serve per tenere al sicuro l'accesso del sito. Dopo lo sblocco il lavoro riprende da solo.",
  domain: "Il sito è diverso da quello della fonte.",
  cost: "Si paga una volta sola: poi le letture di questo sito sono senza AI.",
  retry: "La finestra era ancora aperta, ma non ho visto l'accesso riuscire.",
}

export default function LearnQuestion({
  learning,
  captchas,
}: {
  learning: Learning
  captchas: number
}) {
  const queryClient = useQueryClient()
  const { state, busy } = learning
  const first = useRef<HTMLDivElement>(null)
  const question = state?.question ?? null
  const kind = questionKind(question)
  const address = kind === "domain" ? fullAddress(question) : ""
  useEffect(() => {
    if (question)
      first.current?.querySelector<HTMLButtonElement>("button")?.focus()
  }, [question])
  if (!question) return null
  return (
    <section
      role="alertdialog"
      aria-labelledby="learn-q"
      className="flex flex-col gap-2 rounded-md border border-warning/40 bg-warning-soft p-3 text-sm"
      data-testid="domanda-apprendimento"
      data-kind={kind}
    >
      <p id="learn-q" className="font-medium">
        {kind === "domain"
          ? "La pagina di accesso non è sul sito della fonte."
          : question}
      </p>
      {kind === "domain" && (
        <p
          className="rounded bg-surface-2 p-2 font-mono text-xs break-all"
          data-testid="indirizzo-completo"
        >
          {address || "Indirizzo non leggibile: non lo apro."}
        </p>
      )}
      {WHY[kind] && <p className="text-muted-foreground">{WHY[kind]}</p>}
      {kind === "captcha" && captchas > 0 && (
        <p className="text-xs text-muted-foreground">
          CAPTCHA incontrati: {captchas}
        </p>
      )}
      <div ref={first} className="flex flex-wrap gap-2">
        {kind === "vault" && (
          <Button
            size="sm"
            onClick={() =>
              queryClient.invalidateQueries({ queryKey: [K.vault] })
            }
          >
            Sblocca la cassaforte
          </Button>
        )}
        {answersFor(kind, address).map((a) => (
          <Button
            key={a.answer + a.label}
            size="sm"
            variant={a.primary ? "default" : "outline"}
            disabled={busy}
            onClick={() => learning.answer(a.answer)}
          >
            {a.label}
          </Button>
        ))}
      </div>
    </section>
  )
}
