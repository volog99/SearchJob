// Elenco dei contatti: colonna «Scadenza» e pulizia della cache dopo l'eliminazione.
import type { QueryClient } from "@tanstack/react-query"

import type { ContactRow } from "@/client"
import { formatDate } from "@/lib/dates"
import { K } from "@/lib/queryKeys"

/** Prima il promemoria aperto più vicino, poi la cancellazione automatica. */
export function deadlineText(row: ContactRow): string {
  if (row.next_reminder) return `${formatDate(row.next_reminder)} (promemoria)`
  if (row.expires_at) return `${formatDate(row.expires_at)} (si cancella)`
  return "—"
}

/** Contatto eliminato: la sua scheda esce dalla cache senza ricaricarsi (darebbe «Contatto non trovato»). */
export function forgetContact(queryClient: QueryClient, contactId: string) {
  const key = ["contact", contactId]
  queryClient.cancelQueries({ queryKey: key, exact: true })
  queryClient.removeQueries({ queryKey: key, exact: true })
  queryClient.invalidateQueries({ queryKey: [K.contacts] })
}
