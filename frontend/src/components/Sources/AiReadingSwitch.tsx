// «Leggi con l'AI invece della ricetta» per un sito letto con una ricetta (spec estrazione locale §4b, Provider AI
// liberi §3; `PATCH /sources/{id}` con `ai_reading`): alternativa scelta per sito, di serie resta la ricetta. Accanto,
// con quale AI legge l'Estrattore (stima del costo) e il link per cambiarla.
import { useMutation, useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { useEffect, useState } from "react"

import { AiService, type Estimate, type Source, SourcesService } from "@/client"
import { Switch } from "@/components/ui/switch"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"

/** Chiave di `Source.config` scritta dal backend (`recipe_page.AI_READING`): il nome resta quello di prima. */
export const AI_READING = "modello_locale"
export const AI_ROLE = "estrattore"

export const AI_READING_HELP =
  "La ricetta è veloce ma si rompe quando il sito cambia; l'AI regge i cambi. Sul PC usa la scheda video, in cloud costa token e il testo è pseudonimizzato."

/** Con quale AI legge l'Estrattore, in parole semplici; vuoto finché la stima non arriva. */
export function aiReadingProvider(estimate: Estimate | undefined): string {
  if (!estimate) return ""
  if (estimate.choice_pending)
    return "Solo con un modello sul PC finché non si sceglie con quale AI leggere i siti"
  if (!estimate.available || !estimate.provider) return "Nessuna AI collegata"
  const where = estimate.local ? "sul PC" : "cloud, pseudonimizzato"
  const model = estimate.model ? ` (${estimate.model})` : ""
  return `Con ${estimate.provider}${model}, ${where}`
}

export default function AiReadingSwitch({
  source,
  onDone,
  indent = false,
}: {
  source: Source
  onDone: () => void
  indent?: boolean
}) {
  const { showErrorToast } = useCustomToast()
  const saved = source.config?.[AI_READING] === true
  const [on, setOn] = useState(saved) // cambia subito sullo schermo, poi si salva
  useEffect(() => setOn(saved), [saved])
  const { data: estimate } = useQuery({
    queryKey: [K.aiEstimate, AI_ROLE, 1],
    queryFn: () =>
      AiService.readEstimate({ query: { role: AI_ROLE, calls: 1 } }).then(
        (r) => r.data,
      ),
    staleTime: 60_000,
  })
  const save = useMutation({
    mutationFn: (value: boolean) =>
      SourcesService.setSourceStatus({
        path: { source_id: source.id ?? "" },
        body: { ai_reading: value },
      }),
    onError: (e) => {
      setOn(saved)
      showErrorToast(errorText(e))
    },
    onSettled: onDone,
  })
  const id = `lettura-ai-${source.id}`
  const provider = aiReadingProvider(estimate)
  return (
    <span
      className={`flex basis-full flex-col gap-0.5 text-[13px] ${indent ? "pl-11" : ""}`}
    >
      <span className="flex flex-wrap items-center gap-2">
        <Switch
          id={id}
          checked={on}
          disabled={save.isPending}
          aria-describedby={`${id}-aiuto`}
          onCheckedChange={(value) => {
            setOn(value)
            save.mutate(value)
          }}
        />
        <label htmlFor={id}>Leggi con l'AI invece della ricetta</label>
        {provider && (
          <span className="text-muted-foreground" data-testid="lettura-ai-con">
            {provider} ·{" "}
            <Link
              to="/settings/$section"
              params={{ section: "ai" }}
              className="underline"
            >
              Impostazioni → AI
            </Link>
          </span>
        )}
      </span>
      <span id={`${id}-aiuto`} className="text-muted-foreground">
        {AI_READING_HELP}
      </span>
    </span>
  )
}
