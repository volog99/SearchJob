// F65: ogni campo dell'utente si salva da solo quando lo si lascia; «Annulla» rimanda il valore di prima.
import type { UserPublic, UserUpdate } from "@/client"

export type Editable = Pick<
  UserPublic,
  "email" | "full_name" | "is_superuser" | "is_active"
>
/** `undo` è `null` per ciò che non si può rimettere (la password). */
export type Change = {
  body: UserUpdate
  undo: UserUpdate | null
  label: string
}
export type Outcome = Change | { error: string } | null

export const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/

export function nameChange(user: Editable, value: string): Change | null {
  const next = value.trim()
  const before = user.full_name ?? ""
  if (next === before) return null
  return {
    body: { full_name: next || null },
    undo: { full_name: user.full_name ?? null },
    label: `nome → ${next || "Non indicato"}`,
  }
}

export function emailChange(user: Editable, value: string): Outcome {
  const next = value.trim()
  if (next === user.email) return null
  if (!EMAIL.test(next))
    return { error: `Indirizzo email non valido: resta ${user.email}` }
  return {
    body: { email: next },
    undo: { email: user.email },
    label: `email → ${next}`,
  }
}

export function flagChange(
  user: Editable,
  field: "is_superuser" | "is_active",
  value: boolean,
): Change | null {
  if (Boolean(user[field]) === value) return null
  const words =
    field === "is_superuser"
      ? ["amministratore", "non più amministratore"]
      : ["attivo", "non attivo"]
  return {
    body: { [field]: value },
    undo: { [field]: !value },
    label: words[value ? 0 : 1],
  }
}

export function passwordChange(password: string, confirm: string): Outcome {
  if (!password || !confirm) return null
  if (password.length < 8)
    return { error: "La password deve avere almeno 8 caratteri" }
  if (password !== confirm)
    return { error: "Le password non coincidono: non la cambio" }
  return {
    body: { password },
    undo: null,
    label: "password cambiata (questa non si può annullare)",
  }
}
