// Invio della risposta a un'offerta a un contatto della candidatura (spec Confronto offerte §4).
import { useMutation, useQuery } from "@tanstack/react-query"
import { useState } from "react"

import { ContactsService, OffersService } from "@/client"
import { errorReason } from "@/components/Settings/useAppSettings"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { K } from "@/lib/queryKeys"

export default function SendReply({
  appId,
  company,
  text,
}: {
  appId: string
  company: string | null
  text: string
}) {
  const [to, setTo] = useState("")
  const [subject, setSubject] = useState(
    `Re: proposta di lavoro${company ? ` — ${company}` : ""}`,
  )
  const [sent, setSent] = useState(false)
  const contacts = useQuery({
    queryKey: [K.offerContacts, appId],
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
    meta: { errorToast: false }, // l'errore resta sotto il pulsante
    onSuccess: () => setSent(true),
  })
  if ((contacts.data ?? []).length === 0)
    return (
      <p className="text-xs text-muted-foreground">
        Nessun contatto con email per questa candidatura: aggiungilo in
        Contatti, oppure copia il testo.
      </p>
    )
  return (
    <div className="flex flex-col gap-1">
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
      {send.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorReason(send.error)}
        </p>
      )}
    </div>
  )
}
