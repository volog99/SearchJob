// «Dimentica la sessione»: conferma sul posto, che dice cosa si cancella. Niente toast con «Annulla»: i cookie
// cancellati non tornano.
import { useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { SourcesService } from "@/client"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"

export default function ForgetSession({
  sourceId,
  name,
  onDone,
}: {
  sourceId: string
  name: string
  onDone?: () => void
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast } = useCustomToast()
  const [asking, setAsking] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const forget = async () => {
    setBusy(true)
    setError("")
    try {
      await SourcesService.forgetCredentials({ path: { source_id: sourceId } })
      setAsking(false)
      showSuccessToast(
        "Sessione dimenticata: per rileggere il sito rifai l'accesso",
      )
      queryClient.invalidateQueries({ queryKey: [K.learning] })
      onDone?.()
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }
  if (!asking)
    return (
      <Button
        size="sm"
        variant="outline"
        onClick={() => setAsking(true)}
        aria-label={`Dimentica la sessione di ${name}`}
      >
        Dimentica la sessione
      </Button>
    )
  return (
    <fieldset
      className="flex min-w-0 flex-wrap items-center gap-2 rounded-md border border-destructive/40 bg-destructive-soft px-2 py-1 text-[13px]"
      data-testid="conferma-dimentica"
    >
      <legend className="sr-only">
        Conferma: dimentica la sessione di {name}
      </legend>
      <span>
        Si cancella dalla cassaforte l'accesso salvato di {name}. Le istruzioni
        di lettura restano; per rileggere il sito rifai l'accesso. Non si può
        annullare.
      </span>
      <Button
        size="sm"
        variant="destructive"
        disabled={busy}
        onClick={forget}
        autoFocus
      >
        Sì, dimentica
      </Button>
      <Button
        size="sm"
        variant="outline"
        disabled={busy}
        onClick={() => setAsking(false)}
      >
        No, tienila
      </Button>
      {error && (
        <span role="alert" className="w-full text-destructive">
          {error}
        </span>
      )}
    </fieldset>
  )
}
