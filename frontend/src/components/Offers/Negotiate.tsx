// «Prepara risposta per trattare» (spec Confronto offerte §2, §4): bozza modificabile, mai la retribuzione attuale.
import { useMutation } from "@tanstack/react-query"
import { useState } from "react"

import { OffersService } from "@/client"
import { errorReason } from "@/components/Settings/useAppSettings"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { useCopyToClipboard } from "@/hooks/useCopyToClipboard"

export default function Negotiate({
  appId,
  company,
}: {
  appId: string
  company: string | null
}) {
  const [cite, setCite] = useState(false)
  const [text, setText] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [copied, copy] = useCopyToClipboard()
  const draft = useMutation({
    mutationFn: () =>
      OffersService.draftReply({
        path: { application_id: appId },
        body: { cite_others: cite },
      }).then((r) => r.data),
    onMutate: () => setError(null),
    onSuccess: (d) => setText(d.text),
    onError: (err) => setError(errorReason(err)),
  })
  return (
    <section className="flex max-w-3xl flex-col gap-3 rounded-lg border p-4">
      <h2 className="text-lg font-semibold">
        Prepara risposta per trattare — {company ?? "offerta"}
      </h2>
      <label className="flex min-h-11 items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={cite}
          onChange={(e) => setCite(e.target.checked)}
        />
        Posso citare le altre proposte (solo la cifra, mai il nome dell'azienda)
      </label>
      <div>
        <Button onClick={() => draft.mutate()} disabled={draft.isPending}>
          {draft.isPending ? "Scrivo…" : "Prepara la bozza"}
        </Button>
      </div>
      {error && <p className="text-sm text-destructive">{error}</p>}
      {text && (
        <>
          <Label htmlFor={`bozza-${appId}`}>Bozza (modificabile)</Label>
          <textarea
            id={`bozza-${appId}`}
            rows={7}
            className="rounded-md border p-2 text-sm"
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <div>
            <Button variant="outline" onClick={() => copy(text)}>
              {copied === text ? "Copiato" : "Copia"}
            </Button>
          </div>
        </>
      )}
    </section>
  )
}
