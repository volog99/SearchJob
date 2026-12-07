// «Copia dell'annuncio» (F26): il testo come SearchJob l'ha salvato, leggibile anche se il sito lo toglie.
// Si carica solo all'apertura; senza testo dice la verità (nessun riquadro finto) e rimanda al link, se c'è.
import { useQuery } from "@tanstack/react-query"
import { Copy } from "lucide-react"
import { useState } from "react"

import { ApplicationsService } from "@/client"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDate } from "@/lib/dates"
import { K } from "@/lib/queryKeys"

export default function PostingCopy({ appId }: { appId: string }) {
  const [open, setOpen] = useState(false)
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const posting = useQuery({
    queryKey: [K.applicationPosting, appId],
    queryFn: () =>
      ApplicationsService.readPosting({
        path: { application_id: appId },
      }).then((r) => r.data),
    enabled: open,
  })
  const data = posting.data
  const copy = async () => {
    const text = [
      data?.text,
      ...(data?.requirements ?? []).map((r) => `- ${r}`),
    ]
      .filter(Boolean)
      .join("\n")
    try {
      if (!navigator.clipboard?.writeText) throw new Error("no clipboard")
      await navigator.clipboard.writeText(text)
      showSuccessToast("Testo dell'annuncio copiato")
    } catch {
      showErrorToast(
        "Non sono riuscito a copiare: seleziona il testo e copialo a mano",
      )
    }
  }
  return (
    <details
      className="border-b p-4"
      data-testid="copia-annuncio"
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary className="cursor-pointer font-semibold">
        Copia dell'annuncio
      </summary>
      {posting.isError ? (
        <p className="mt-2 text-[13px] text-muted-foreground">
          Non riesco a leggere la copia.{" "}
          <button
            type="button"
            className="underline underline-offset-4"
            onClick={() => posting.refetch()}
          >
            Riprova
          </button>
        </p>
      ) : !data ? (
        <p className="mt-2 text-[13px] text-muted-foreground">Carico…</p>
      ) : !data.text && data.requirements.length === 0 ? (
        <p className="mt-2 text-[13px] text-muted-foreground">
          Di questo annuncio non è stato salvato il testo.
          {data.url && (
            <>
              {" "}
              <a
                href={data.url}
                target="_blank"
                rel="noreferrer"
                className="underline underline-offset-4"
              >
                Apri il link originale
              </a>
            </>
          )}
        </p>
      ) : (
        <div className="mt-2 flex flex-col gap-2">
          <p className="text-[13px] text-muted-foreground">
            {data.frozen && data.saved_at
              ? `Copia congelata il ${formatDate(data.saved_at)}, quando l'hai inviata: non cambia, anche se l'annuncio viene riletto.`
              : data.saved_at
                ? `Come era il ${formatDate(data.saved_at)}, quando hai preparato la candidatura.`
                : "Come l'ha salvato SearchJob."}
          </p>
          {data.text && (
            <p className="max-h-60 overflow-y-auto whitespace-pre-line text-[13px] leading-5">
              {data.text}
            </p>
          )}
          {data.requirements.length > 0 && (
            <ul className="list-disc pl-5 text-[13px]">
              {data.requirements.map((r) => (
                <li key={r}>{r}</li>
              ))}
            </ul>
          )}
          <div>
            <Button size="sm" variant="outline" onClick={copy}>
              <Copy aria-hidden="true" />
              Copia il testo
            </Button>
          </div>
        </div>
      )}
    </details>
  )
}
