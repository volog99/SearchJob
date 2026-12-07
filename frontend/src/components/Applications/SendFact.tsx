// Una riga del dettaglio dell'invio (spec dell'invio §8): ricetta, segnali con la spunta, giudizio.
import { Check, Minus } from "lucide-react"

import { recipeText, signalLines } from "./eventLog"

export default function SendFact({
  title,
  detail,
}: {
  title: string
  detail: string
}) {
  if (title === "Ricetta") return recipeText(detail)
  const lines = title === "Segnali" ? signalLines(detail) : null
  if (!lines) return detail
  return (
    <ul className="flex flex-col gap-1">
      {lines.map(({ label, value }) => (
        <li key={label} className="flex items-start gap-1.5">
          {value === "sì" ? (
            <Check
              className="mt-0.5 size-4 shrink-0 text-success"
              aria-hidden="true"
            />
          ) : (
            <Minus
              className="mt-0.5 size-4 shrink-0 text-muted-foreground"
              aria-hidden="true"
            />
          )}
          <span>
            {label}: {value}
          </span>
        </li>
      ))}
    </ul>
  )
}
