import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { Copy } from "lucide-react"
import { type ReactNode, useEffect, useState } from "react"

import { type ContactPatch, ContactsService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import FromNotes from "@/components/Notes/FromNotes"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet"
import useCustomToast from "@/hooks/useCustomToast"
import { useFocusReturn } from "@/hooks/useFocusReturn"
import { formatDate } from "@/lib/dates"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import CallDialog from "./CallDialog"
import ContactHistory from "./ContactHistory"
import { forgetContact } from "./contactRows"
import Relationship from "./Relationship"
import Reminders from "./Reminders"
import WriteEmailDialog from "./WriteEmailDialog"

const FIELDS: [keyof ContactPatch, string][] = [
  ["name", "Nome"],
  ["role", "Ruolo"],
  ["company_name", "Azienda"],
  ["email", "Email"],
  ["phone", "Telefono"],
  ["linkedin_url", "Profilo LinkedIn (solo link, mai letto)"],
  ["notes", "Note"],
]

function Kv({ label, children }: { label: string; children: ReactNode }) {
  return (
    <>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="min-w-0">{children ?? "—"}</dd>
    </>
  )
}

/** «Copia» come icona accanto al valore: niente scritta con l'email per intero. */
function CopyButton({ what, value }: { what: string; value: string }) {
  const { showErrorToast, showSuccessToast } = useCustomToast()
  const copy = async () => {
    try {
      if (!navigator.clipboard?.writeText) throw new Error("no clipboard")
      await navigator.clipboard.writeText(value)
      showSuccessToast(`Ho copiato ${what}`)
    } catch {
      showErrorToast(
        `Non sono riuscito a copiare ${what}: selezionalo e copialo a mano`,
      )
    }
  }
  return (
    <Button
      type="button"
      size="icon"
      variant="ghost"
      className="size-6 shrink-0 touch:size-10"
      aria-label={`Copia ${what}`}
      title={`Copia ${what}`}
      onClick={copy}
    >
      <Copy className="size-3.5" aria-hidden />
    </Button>
  )
}

/** Scheda contatto (spec Contatti §7): dati modificabili, azioni rapide, storico, promemoria. */
export default function ContactSheet({
  contactId,
  onClose,
  inline,
  onDirtyChange,
}: {
  contactId?: string
  onClose: () => void
  /** Modifiche non salvate nei campi: la pagina le usa per chiedere conferma prima di cambiare riga (due colonne). */
  onDirtyChange?: (dirty: boolean) => void
  /** Due colonne: la scheda sta accanto all'elenco invece che in un pannello laterale. */
  inline?: boolean
}) {
  const confirm = useConfirm()
  const returnFocus = useFocusReturn(Boolean(contactId))
  const queryClient = useQueryClient()
  const { showErrorToast, showSuccessToast } = useCustomToast()
  // i campi con l'id del contatto a cui appartengono: cambiando riga non si confrontano con il contatto sbagliato
  const [form, setForm] = useState<{
    id?: string
    values: Record<string, string>
  }>({ values: {} })
  const values = form.values
  const [writing, setWriting] = useState(false)
  const [calling, setCalling] = useState(false)
  // i 7 campi si aprono solo con «Modifica»: il riepilogo sopra basta per leggere (R10a)
  const [editing, setEditing] = useState(false)
  // biome-ignore lint/correctness/useExhaustiveDependencies: si richiude a ogni cambio di contatto
  useEffect(() => setEditing(false), [contactId])
  const detail = useQuery({
    queryKey: [K.contact, contactId],
    queryFn: () =>
      ContactsService.readContact({
        path: { contact_id: contactId ?? "" },
      }).then((r) => r.data),
    enabled: Boolean(contactId),
  })
  const c = detail.data?.contact
  const resetValues = () => {
    if (c)
      setForm({
        id: c.id,
        values: Object.fromEntries(
          FIELDS.map(([k]) => [k, (c[k] as string) ?? ""]),
        ),
      })
  }
  useEffect(resetValues, [c])
  const dirty = Boolean(
    c &&
      form.id === c.id &&
      FIELDS.some(([k]) => (values[k] ?? "") !== ((c[k] as string) ?? "")),
  )
  useEffect(() => {
    onDirtyChange?.(dirty)
  }, [dirty, onDirtyChange])
  // la scheda sparisce (un'altra riga, la pagina cambia): niente «modifiche» rimaste appese
  useEffect(() => () => onDirtyChange?.(false), [onDirtyChange])
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: [K.contact, contactId] })
    queryClient.invalidateQueries({ queryKey: [K.contacts] })
  }
  const patch = useMutation({
    mutationFn: (body: ContactPatch) =>
      ContactsService.updateContact({
        path: { contact_id: contactId ?? "" },
        body,
      }),
    onSuccess: () => {
      showSuccessToast("Contatto aggiornato")
      setEditing(false)
      refresh()
    },
    onError: handleError.bind(showErrorToast),
  })
  const remove = useMutation({
    mutationFn: () =>
      ContactsService.deleteContact({ path: { contact_id: contactId ?? "" } }),
    onSuccess: () => {
      // la scheda non si ricarica: il contatto non esiste più («Contatto non trovato»)
      if (contactId) forgetContact(queryClient, contactId)
      showSuccessToast("Contatto eliminato")
      onClose()
    },
    onError: handleError.bind(showErrorToast),
  })
  const blocked = detail.data?.blocked_reason
  const application = detail.data?.links.find((l) => l.application_id)
  const nextStep = [...(detail.data?.reminders ?? [])]
    .filter((r) => !r.done)
    .sort((a, b) => a.due_at.localeCompare(b.due_at))[0]
  const content = detail.data && c && (
    <div className="flex flex-col gap-5 p-4">
      <SheetHeader className="p-0">
        {inline ? (
          <h2 className="text-base leading-6 font-semibold">
            {detail.data.title}
          </h2>
        ) : (
          <SheetTitle>{detail.data.title}</SheetTitle>
        )}
        <div className="flex gap-2">
          {c.status === "do_not_contact" && (
            <Badge variant="destructive">Non contattare</Badge>
          )}
          {c.email_bounced && <Badge variant="outline">Email rimbalzata</Badge>}
          {c.expires_at && (
            <Badge variant="outline">Scade il {formatDate(c.expires_at)}</Badge>
          )}
        </div>
      </SheetHeader>
      <div className="flex flex-wrap gap-2">
        <Button
          size="sm"
          disabled={Boolean(blocked) || !c.email}
          onClick={() => setWriting(true)}
        >
          Scrivi email
        </Button>
        {c.phone && (
          <Button size="sm" variant="outline" asChild>
            <a href={`tel:${c.phone}`}>Chiama</a>
          </Button>
        )}
        <Button size="sm" variant="outline" onClick={() => setCalling(true)}>
          Segna chiamata
        </Button>
        <Button
          size="sm"
          variant="outline"
          aria-expanded={editing}
          onClick={() => {
            if (editing) resetValues()
            setEditing((e) => !e)
          }}
        >
          {editing ? "Annulla le modifiche" : "Modifica"}
        </Button>
      </div>
      <dl
        className="grid grid-cols-[6.5rem_minmax(0,1fr)] gap-x-3 gap-y-1.5 text-sm"
        data-testid="contatto-riepilogo"
      >
        <Kv label="Email">
          {c.email ? (
            <span className="flex items-center gap-1">
              <span className="min-w-0 truncate">{c.email}</span>
              <CopyButton what="l'email" value={c.email} />
            </span>
          ) : null}
        </Kv>
        <Kv label="Telefono">
          {c.phone ? (
            <span className="flex items-center gap-1">
              <span className="font-mono">{c.phone}</span>
              <CopyButton what="il telefono" value={c.phone} />
            </span>
          ) : null}
        </Kv>
        <Kv label="Azienda">
          {c.company_name ? (
            // senza id si cerca per nome: la pagina Aziende dice chiaro se non la trova, mai un'altra azienda
            <Link
              to="/aziende"
              search={{ c: c.company_id ?? c.company_name }}
              className="underline-offset-2 hover:underline"
            >
              {c.company_name}
            </Link>
          ) : null}
        </Kv>
        <Kv label="Candidatura">
          {application ? (
            <Link
              to="/candidature"
              search={{ app: application.application_id ?? undefined }}
              className="underline-offset-2 hover:underline"
            >
              {application.job_title ?? "Apri la candidatura"}
            </Link>
          ) : null}
        </Kv>
        <Kv label="Prossimo passo">
          {nextStep
            ? `${formatDate(nextStep.due_at)}${nextStep.text ? ` · ${nextStep.text}` : ""}`
            : null}
        </Kv>
      </dl>
      {blocked && <p className="text-sm text-destructive">{blocked}</p>}
      {editing && (
        <form
          className="grid gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            patch.mutate(values as ContactPatch)
          }}
        >
          {FIELDS.map(([k, label]) => (
            <div key={k} className="grid gap-1">
              <Label htmlFor={`contatto-${k}`}>{label}</Label>
              <Input
                id={`contatto-${k}`}
                value={values[k] ?? ""}
                onChange={(e) =>
                  setForm((f) => ({
                    ...f,
                    values: { ...f.values, [k]: e.target.value },
                  }))
                }
              />
            </div>
          ))}
          <Button
            type="submit"
            size="sm"
            variant="outline"
            disabled={patch.isPending}
          >
            Salva modifiche
          </Button>
        </form>
      )}
      <Relationship contact={c} lastContact={detail.data.events[0]?.at} />
      <FromNotes kind="contact" targetId={c.id ?? ""} />
      <ContactHistory detail={detail.data} />
      <Reminders contactId={c.id ?? ""} items={detail.data.reminders} />
      <div className="flex flex-wrap items-center gap-2 border-t pt-3">
        <Button
          size="sm"
          variant={c.status === "do_not_contact" ? "outline" : "ghost"}
          className={c.status === "do_not_contact" ? "" : "text-destructive"}
          onClick={() =>
            patch.mutate({
              status:
                c.status === "do_not_contact" ? "normal" : "do_not_contact",
            })
          }
        >
          {c.status === "do_not_contact" ? "Riattiva" : "Non contattare"}
        </Button>
        <Button
          size="sm"
          variant="ghost"
          className="text-destructive"
          onClick={async () => {
            if (await confirm("Eliminare il contatto con il suo storico?"))
              remove.mutate()
          }}
        >
          Elimina contatto
        </Button>
      </div>
      <WriteEmailDialog
        contactId={c.id ?? ""}
        bounced={c.email_bounced ?? false}
        open={writing}
        onOpenChange={setWriting}
      />
      <CallDialog
        contactId={c.id ?? ""}
        open={calling}
        onOpenChange={setCalling}
      />
    </div>
  )
  if (inline)
    return (
      <aside
        aria-label="Contatto selezionato"
        className="bg-card sticky top-4 max-h-[calc(100dvh-2rem)] overflow-y-auto rounded-lg border"
      >
        {content || (
          <p className="text-muted-foreground p-6 text-sm">
            Scegli un contatto dall'elenco per vederne la scheda.
          </p>
        )}
      </aside>
    )
  return (
    <Sheet
      open={Boolean(contactId)}
      onOpenChange={async (o) => {
        if (o) return
        // modifiche non salvate: Esc o il clic fuori non le buttano via in silenzio (G10)
        if (
          dirty &&
          !(await confirm({
            title: "Uscire con modifiche non salvate?",
            description: "Le modifiche ai campi del contatto andranno perse.",
            confirmLabel: "Esci senza salvare",
          }))
        )
          return
        onClose()
      }}
    >
      <SheetContent
        onCloseAutoFocus={returnFocus}
        className="w-full overflow-y-auto sm:max-w-lg"
        aria-describedby={undefined}
      >
        {content}
      </SheetContent>
    </Sheet>
  )
}
