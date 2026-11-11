import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useNavigate } from "@tanstack/react-router"
import { useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { ContactsService } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { serverDate } from "@/lib/dates"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"

const FIELDS: [string, string][] = [
  ["name", "Nome"],
  ["role", "Ruolo"],
  ["company_name", "Azienda"],
  ["email", "Email"],
  ["phone", "Telefono"],
]

/** Inserimento a mano: basta un'email o un telefono (spec Contatti §4). */
export default function AddContactDialog({
  profileId,
  startOpen,
  onOpened,
}: {
  profileId: string
  /** Aperta subito («Nuovo contatto» dalla palette); `onOpened` toglie il parametro dall'URL. */
  startOpen?: boolean
  onOpened?: () => void
}) {
  const [open, setOpen] = useState(Boolean(startOpen))
  useEffect(() => {
    if (!startOpen) return
    setOpen(true)
    onOpened?.()
  }, [startOpen, onOpened])
  const [values, setValues] = useState<Record<string, string>>({})
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const navigate = useNavigate()
  const started = useRef(0)
  const save = useMutation({
    mutationFn: () => {
      started.current = Date.now()
      return ContactsService.createContact({
        path: { profile_id: profileId },
        body: Object.fromEntries(
          Object.entries(values).filter(([, v]) => v.trim()),
        ),
      })
    },
    onSuccess: ({ data }) => {
      setOpen(false)
      setValues({})
      queryClient.invalidateQueries({ queryKey: [K.contacts, profileId] })
      // stessa email o telefono: il server restituisce il contatto che c'era già (G9)
      if (serverDate(data.created_at ?? "").getTime() < started.current - 5000)
        toast.info(`Esiste già: ${data.name || data.email || data.phone}`, {
          action: {
            label: "Apri",
            onClick: () =>
              navigate({ to: "/contatti", search: { c: data.id } }),
          },
        })
    },
    onError: handleError.bind(showErrorToast),
  })
  const empty = !values.email?.trim() && !values.phone?.trim()
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <Button onClick={() => setOpen(true)}>Aggiungi contatto</Button>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Nuovo contatto</DialogTitle>
        </DialogHeader>
        <form
          className="grid gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            if (!empty && !save.isPending) save.mutate()
          }}
        >
          {FIELDS.map(([key, label]) => (
            <div key={key} className="grid gap-1">
              <Label htmlFor={`nuovo-${key}`}>{label}</Label>
              <Input
                id={`nuovo-${key}`}
                value={values[key] ?? ""}
                onChange={(e) =>
                  setValues((v) => ({ ...v, [key]: e.target.value }))
                }
              />
            </div>
          ))}
          <p className="text-xs text-muted-foreground">
            Serve almeno un'email o un telefono.
          </p>
          <DialogFooter>
            <Button type="submit" disabled={empty || save.isPending}>
              Salva
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
