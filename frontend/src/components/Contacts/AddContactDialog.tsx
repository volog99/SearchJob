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
import { useFocusReturn } from "@/hooks/useFocusReturn"
import { serverDate } from "@/lib/dates"
import { K, refetchAfterWrite } from "@/lib/queryKeys"
import { handleError } from "@/utils"

const FIELDS: [string, string][] = [
  ["name", "Nome"],
  ["role", "Ruolo"],
  ["company_name", "Azienda"],
  ["email", "Email"],
  ["phone", "Telefono"],
]

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/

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
  const returnFocus = useFocusReturn(open)
  useEffect(() => {
    if (!startOpen) return
    setOpen(true)
    onOpened?.()
  }, [startOpen, onOpened])
  const [values, setValues] = useState<Record<string, string>>({})
  const queryClient = useQueryClient()
  const { showErrorToast, showSuccessToast } = useCustomToast()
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
      // la prima lettura dell'elenco può essere ancora in corso: `invalidateQueries` da solo si accoderebbe a
      // quella e mostrerebbe l'elenco di prima del contatto (errore 317)
      void refetchAfterWrite(queryClient, [K.contacts, profileId])
      // stessa email o telefono: il server restituisce il contatto che c'era già (G9)
      const existed =
        serverDate(data.created_at ?? "").getTime() < started.current - 5000
      // creare, modificare ed eliminare danno tutti un avviso (G34)
      if (!existed) showSuccessToast("Contatto aggiunto")
      if (existed)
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
  // email controllata sul campo (G25): niente avviso a sorpresa dopo l'invio
  const [touched, setTouched] = useState(false)
  const badEmail =
    Boolean(values.email?.trim()) && !EMAIL.test(values.email.trim())
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <Button onClick={() => setOpen(true)}>Aggiungi contatto</Button>
      <DialogContent onCloseAutoFocus={returnFocus}>
        <DialogHeader>
          <DialogTitle>Aggiungi contatto</DialogTitle>
        </DialogHeader>
        <form
          className="grid gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            if (!empty && !badEmail && !save.isPending) save.mutate()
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
                onBlur={key === "email" ? () => setTouched(true) : undefined}
                aria-invalid={key === "email" && touched && badEmail}
                aria-describedby={
                  key === "email" && touched && badEmail
                    ? "nuovo-email-errore"
                    : undefined
                }
              />
              {key === "email" && touched && badEmail && (
                <p id="nuovo-email-errore" className="text-xs text-destructive">
                  Email non valida: controlla la chiocciola e il dominio (es.
                  nome@ditta.it).
                </p>
              )}
            </div>
          ))}
          <p className="text-xs text-muted-foreground">
            Serve almeno un'email o un telefono.
          </p>
          <DialogFooter>
            <Button
              type="submit"
              disabled={empty || badEmail || save.isPending}
            >
              Salva
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
