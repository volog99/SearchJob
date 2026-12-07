// «Rivedi da capo»: rileggere il sito usa l'AI, quindi un clic mostra il costo e ne serve un secondo sul posto.
// Il «sì» dato al primo apprendimento non vale per questa spesa.
import { useState } from "react"

import AiCost from "@/components/Common/AiCost"
import { Button } from "@/components/ui/button"
import type { Learning } from "./useSiteLearning"

export default function ReviewAgain({ learning }: { learning: Learning }) {
  const [asking, setAsking] = useState(false)
  if (!asking)
    return (
      <Button
        variant="outline"
        disabled={learning.busy}
        onClick={() => setAsking(true)}
      >
        Rivedi da capo
      </Button>
    )
  return (
    <fieldset
      className="flex min-w-0 flex-wrap items-center gap-2 text-sm"
      data-testid="conferma-rivedi"
    >
      <legend className="sr-only">Conferma: rileggo il sito da capo</legend>
      <span>
        Rileggo il sito da capo con l'AI. <AiCost aiRole="cacciatore" />
      </span>
      <Button
        size="sm"
        autoFocus
        disabled={learning.busy}
        onClick={async () => {
          await learning.review(true)
          setAsking(false)
        }}
      >
        Sì, rileggo
      </Button>
      <Button size="sm" variant="outline" onClick={() => setAsking(false)}>
        No
      </Button>
    </fieldset>
  )
}
