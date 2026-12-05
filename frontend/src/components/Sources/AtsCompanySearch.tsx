// Cerca un'azienda per nome nel catalogo locale e propone l'indirizzo del suo sito di selezione (piano
// fonti-mappa F2). Scegliere riempie solo il campo: la fonte la aggiunge l'utente. Senza catalogo non compare nulla.
import { keepPreviousData, useQuery } from "@tanstack/react-query"
import { useState } from "react"

import { SourcesService } from "@/client"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useDebounced } from "@/hooks/useDebounced"
import { K } from "@/lib/queryKeys"

export default function AtsCompanySearch({
  onPick,
}: {
  onPick: (url: string) => void
}) {
  const [name, setName] = useState("")
  const q = useDebounced(name).trim()
  const found = useQuery({
    queryKey: [K.atsCompanies, q],
    queryFn: () =>
      SourcesService.searchAtsCompanies({ query: { q } }).then((r) => r.data),
    enabled: q.length >= 2,
    placeholderData: keepPreviousData,
  })
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor="fonti-azienda">Cerca un'azienda per nome</Label>
      <Input
        id="fonti-azienda"
        placeholder="Nome dell'azienda"
        value={name}
        onChange={(e) => setName(e.target.value)}
      />
      {q.length >= 2 && Boolean(found.data?.length) && (
        <ul data-testid="aziende-ats" className="flex flex-col items-start">
          {found.data?.map((c) => (
            <li key={c.url}>
              <Button
                type="button"
                variant="link"
                className="h-auto px-0 py-1"
                onClick={() => {
                  onPick(c.url)
                  setName("")
                }}
              >
                {c.name}: {c.url}
              </Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
