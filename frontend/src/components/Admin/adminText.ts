// Linguette e sottotitolo di /admin (prototipo `P.admin`).
import { plural } from "@/lib/italian"

export type AdminTab = "utenti" | "errori"

/** «Utenti» solo se si possono gestire (amministratore e più utenti); «Errori» c'è sempre. */
export const adminTab = (users: boolean, wanted?: AdminTab): AdminTab =>
  users ? (wanted ?? "utenti") : "errori"

export function adminSubtitle(
  admin: boolean,
  users: number | null,
  open: number | null,
): string {
  const parts = [
    admin && "Solo l'amministratore vede questa pagina",
    users !== null && plural(users, "utente", "utenti"),
    open !== null &&
      (open
        ? plural(open, "errore aperto", "errori aperti")
        : "nessun errore aperto"),
  ].filter(Boolean)
  return (
    parts.join(" · ") ||
    "Gli errori degli agenti AI, con la regola che li evita."
  )
}
