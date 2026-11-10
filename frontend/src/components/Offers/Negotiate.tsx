// «Prepara risposta per trattare» (spec Confronto offerte §2, §4): bozza modificabile, mai la retribuzione attuale.
import { useMutation, useQuery } from "@tanstack/react-query"
import { useState } from "react"

import { ContactsService, OffersService } from "@/client"
import { errorReason } from "@/components/Settings/useAppSettings"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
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
  const [to, setTo] = useState("")
  const [subject, setSubject] = useState(
    `Re: proposta di lavoro${company ? ` — ${company}` : ""}`,
  )
  const [sent, setSent] = useState(false)
  const contacts = useQuery({
    queryKey: ["offer-contacts", appId],
    queryFn: () =>
      OffersService.offerContacts({ path: { application_id: appId } }).then(
        (r) => r.data,
      ),
  })
  const send = useMutation({
    mutationFn: () =>
      ContactsService.sendContactEmail({
        path: { contact_id: to || contacts.data?.[0]?.id || "" },
        body: { subject, body: text },
      }),
    onMutate: () => setError(null),
    onSuccess: () => setSent(true),
    onError: (err) => setError(errorReason(err)),
  })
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
          {(contacts.data ?? []).length > 0 ? (
            <div className="flex flex-wrap items-end gap-2">
              <div className="flex flex-col gap-1">
                <Label htmlFor={`a-${appId}`}>A</Label>
                <select
                  id={`a-${appId}`}
                  className="h-9 rounded-md border bg-background px-2 text-sm"
                  value={to || contacts.data?.[0]?.id}
                  onChange={(e) => setTo(e.target.value)}
                >
                  {(contacts.data ?? []).map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.email})
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex flex-1 flex-col gap-1">
                <Label htmlFor={`oggetto-${appId}`}>Oggetto</Label>
                <Input
                  id={`oggetto-${appId}`}
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                />
              </div>
              <Button
                onClick={() => send.mutate()}
                disabled={send.isPending || sent || !text.trim()}
              >
                {sent ? "Inviata" : send.isPending ? "Invio…" : "Scrivi email"}
              </Button>
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">
              Nessun contatto con email per questa candidatura: aggiungilo in
              Contatti, oppure copia il testo.
            </p>
          )}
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
