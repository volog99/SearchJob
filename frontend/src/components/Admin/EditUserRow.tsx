import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useEffect, useRef, useState } from "react"

import { type UserPublic, UsersService, type UserUpdate } from "@/client"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { formatTime } from "@/hooks/useSaveStatus"
import { K } from "@/lib/queryKeys"
import { extractErrorMessage } from "@/utils"
import {
  type Change,
  emailChange,
  flagChange,
  nameChange,
  type Outcome,
  passwordChange,
} from "./userEdit"

type Field = "full_name" | "email" | "password" | "flags"

/** La riga che si apre sotto l'utente: nessun «Salva», ogni campo parte quando lo si lascia (F65). */
export default function EditUserRow({
  user,
  self,
  onClose,
}: {
  user: UserPublic
  /** Sono io: non posso togliermi amministratore o attivo. */
  self: boolean
  onClose: () => void
}) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  // la riga può chiudersi mentre il salvataggio è in volo: allora l'errore va in un avviso
  const mounted = useRef(true)
  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
    }
  }, [])
  // ciò che il server ha confermato: i confronti non partono da un elenco ancora da rileggere
  const [saved, setSaved] = useState(user)
  const [name, setName] = useState(user.full_name ?? "")
  const [email, setEmail] = useState(user.email)
  const [password, setPassword] = useState("")
  const [confirm, setConfirm] = useState("")
  const [error, setError] = useState<{ field: Field; text: string }>()
  const [last, setLast] = useState<Change & { at: string }>()

  const save = useMutation({
    // in coda: un clic fatto mentre un campo si salva non si perde e non lo scavalca
    scope: { id: `utente-${user.id}` },
    mutationFn: ({ body }: { field: Field; body: UserUpdate; done?: Change }) =>
      UsersService.updateUser({ path: { user_id: user.id }, body }),
    meta: { errorToast: false }, // l'errore sta sul campo
    onSuccess: (_, { field, body, done }) => {
      const { password: sent, ...fields } = body
      setSaved((s) => ({ ...s, ...(fields as Partial<UserPublic>) }))
      setError((e) => (e?.field === field ? undefined : e))
      setLast(done && { ...done, at: formatTime(new Date()) })
      if (sent) {
        setPassword("")
        setConfirm("")
      }
      if (!done && field === "full_name") setName(fields.full_name ?? "")
      if (!done && field === "email" && fields.email) setEmail(fields.email)
      queryClient.invalidateQueries({ queryKey: [K.users] })
      if (self) queryClient.invalidateQueries({ queryKey: [K.currentUser] })
    },
    onError: (e, { field }) => {
      const text = extractErrorMessage(e as never)
      if (mounted.current) setError({ field, text })
      else showErrorToast(`${saved.email}: ${text}`)
    },
  })

  const apply = (field: Field, outcome: Outcome) => {
    if (!outcome) {
      if (error?.field === field) setError(undefined)
      return
    }
    if ("error" in outcome) return setError({ field, text: outcome.error })
    save.mutate({ field, body: outcome.body, done: outcome })
  }
  const undo = () => {
    if (!last?.undo) return
    const field: Field =
      "email" in last.undo
        ? "email"
        : "full_name" in last.undo
          ? "full_name"
          : "flags"
    save.mutate({ field, body: last.undo })
  }
  // una password scritta a metà non si butta in silenzio: la riga resta e lo dice
  const finish = () => {
    if (!password && !confirm) return onClose()
    const outcome = passwordChange(password, confirm)
    if (outcome && !("error" in outcome)) return onClose()
    setError({
      field: "password",
      text: outcome?.error ?? "Ripeti la password per cambiarla",
    })
  }
  const id = (field: string) => `utente-${user.id}-${field}`
  const problem = (field: Field) =>
    error?.field === field && (
      <p id={id(`${field}-errore`)} role="alert" className="text-destructive">
        {error.text}
      </p>
    )
  const invalid = (field: Field) => ({
    "aria-invalid": error?.field === field,
    "aria-describedby":
      error?.field === field ? id(`${field}-errore`) : undefined,
  })
  return (
    <div className="grid gap-3 bg-[var(--s2)] px-4 py-3 text-sm whitespace-normal">
      <div className="grid grid-cols-2 gap-3">
        <div className="grid content-start gap-1">
          <Label htmlFor={id("nome")}>Nome e cognome</Label>
          <Input
            id={id("nome")}
            value={name}
            maxLength={255}
            {...invalid("full_name")}
            onChange={(e) => setName(e.target.value)}
            onBlur={() => apply("full_name", nameChange(saved, name))}
          />
          {problem("full_name")}
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={id("email")}>Email</Label>
          <Input
            id={id("email")}
            type="email"
            value={email}
            {...invalid("email")}
            onChange={(e) => setEmail(e.target.value)}
            onBlur={() => apply("email", emailChange(saved, email))}
          />
          {problem("email")}
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={id("password")}>Nuova password</Label>
          <Input
            id={id("password")}
            type="password"
            autoComplete="new-password"
            value={password}
            {...invalid("password")}
            onChange={(e) => setPassword(e.target.value)}
            onBlur={() => apply("password", passwordChange(password, confirm))}
          />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={id("conferma")}>Conferma password</Label>
          <Input
            id={id("conferma")}
            type="password"
            autoComplete="new-password"
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            onBlur={() => apply("password", passwordChange(password, confirm))}
          />
          {problem("password")}
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-4">
        {(
          [
            ["is_superuser", "Amministratore"],
            ["is_active", "Attivo"],
          ] as const
        ).map(([field, label]) => (
          <div key={field} className="flex items-center gap-2">
            <Checkbox
              id={id(field)}
              checked={Boolean(saved[field])}
              disabled={self}
              aria-describedby={self ? id("io") : undefined}
              onCheckedChange={(v) =>
                apply("flags", flagChange(saved, field, v === true))
              }
            />
            <Label htmlFor={id(field)} className="font-normal">
              {label}
            </Label>
          </div>
        ))}
        {self && (
          <span id={id("io")} className="text-muted-foreground">
            A te stesso non puoi toglierli.
          </span>
        )}
        {problem("flags")}
      </div>
      <div className="flex items-center gap-2">
        <p role="status" className="min-w-0 flex-1 text-foreground-secondary">
          {last
            ? `Ultima modifica alle ${last.at}: ${last.label}.`
            : "Si salva da solo quando lasci un campo."}
        </p>
        {last?.undo && (
          <Button
            variant="ghost"
            size="sm"
            disabled={save.isPending}
            onClick={undo}
          >
            Annulla
          </Button>
        )}
        <Button variant="outline" size="sm" onClick={finish}>
          Fine
        </Button>
      </div>
    </div>
  )
}
