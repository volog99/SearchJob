// Contatti come CRM (spec connettori e carriera §2.6): forza del legame, ultimo contatto e «risentirsi ogni N
// settimane», che porta il contatto in «Da fare oggi». Tutto facoltativo: vuoto = non usato.
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useEffect, useState } from "react"

import { type Contact, type ContactPatch, ContactsService } from "@/client"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"

export const TIES: Record<number, string> = {
  1: "Conoscente",
  2: "Buona conoscenza",
  3: "Legame stretto",
}

export default function Relationship({
  contact,
  lastContact,
}: {
  contact: Contact
  lastContact?: string | null
}) {
  const queryClient = useQueryClient()
  const { showErrorToast, showSuccessToast } = useCustomToast()
  const [weeks, setWeeks] = useState("")
  useEffect(() => {
    setWeeks(contact.recontact_weeks ? String(contact.recontact_weeks) : "")
  }, [contact.recontact_weeks])
  const save = useMutation({
    mutationFn: (body: ContactPatch) =>
      ContactsService.updateContact({
        path: { contact_id: contact.id ?? "" },
        body,
      }),
    onSuccess: () => {
      showSuccessToast("Contatto aggiornato")
      queryClient.invalidateQueries({ queryKey: [K.contact, contact.id] })
      queryClient.invalidateQueries({ queryKey: [K.contacts] })
    },
    onError: handleError.bind(showErrorToast),
  })
  const n = Number(weeks)
  const validWeeks = weeks === "" || (Number.isInteger(n) && n >= 1 && n <= 104)
  return (
    <section aria-labelledby="relazione" className="flex flex-col gap-2">
      <h3 id="relazione" className="font-semibold">
        Relazione
      </h3>
      <p className="text-sm text-muted-foreground">
        Ultimo contatto:{" "}
        {lastContact
          ? new Date(lastContact).toLocaleDateString("it-IT")
          : "nessuno registrato"}
      </p>
      <div className="grid gap-1">
        <Label htmlFor="contatto-legame">Forza del legame</Label>
        <select
          id="contatto-legame"
          className="rounded-md border bg-background p-1 text-sm"
          value={contact.tie_strength ?? ""}
          disabled={save.isPending}
          onChange={(e) =>
            save.mutate({
              tie_strength: e.target.value ? Number(e.target.value) : null,
            })
          }
        >
          <option value="">Non indicata</option>
          {Object.entries(TIES).map(([v, label]) => (
            <option key={v} value={v}>
              {label}
            </option>
          ))}
        </select>
      </div>
      <form
        className="flex items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          if (validWeeks) save.mutate({ recontact_weeks: weeks ? n : null })
        }}
      >
        <div className="grid gap-1">
          <Label htmlFor="contatto-risentirsi">
            Risentirsi ogni (settimane)
          </Label>
          <Input
            id="contatto-risentirsi"
            type="number"
            min={1}
            max={104}
            className="w-28"
            value={weeks}
            placeholder="Mai"
            aria-invalid={!validWeeks}
            onChange={(e) => setWeeks(e.target.value)}
          />
        </div>
        <Button
          type="submit"
          size="sm"
          variant="outline"
          disabled={!validWeeks || save.isPending}
        >
          Salva frequenza
        </Button>
      </form>
      {!validWeeks && (
        <p role="alert" className="text-sm text-destructive">
          Scrivi un numero di settimane tra 1 e 104, o lascia vuoto.
        </p>
      )}
    </section>
  )
}
