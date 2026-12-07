// Elenco dei contatti: colonna «Scadenza» e pulizia della cache dopo l'eliminazione.
import type { QueryClient } from "@tanstack/react-query"

import type { ContactRow } from "@/client"
import { formatDate } from "@/lib/dates"
import { K } from "@/lib/queryKeys"

/** Segno dei contatti importati da Connections.csv: nascosti dalla vista normale (scelta 2b). */
export const NETWORK_LABEL = "Rete LinkedIn"
export const isNetwork = (row: { origin?: string | null }) =>
  row.origin === "linkedin"

/** Indirizzo del profilo da aprire: solo http(s), mai `javascript:` o altro scritto a mano. */
export function profileLink(url?: string | null): string | undefined {
  const value = url?.trim()
  return value && /^https?:\/\//i.test(value) ? value : undefined
}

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

/** Il contatto da mostrare dopo aver eliminato `removedId`: il successivo, o il precedente se era l'ultimo. */
export function nextAfterRemoval<T extends { id?: string }>(
  rows: T[],
  removedId?: string,
): T | undefined {
  const i = rows.findIndex((r) => r.id === removedId)
  if (i < 0) return rows.find((r) => r.id !== removedId)
  return rows[i + 1] ?? rows[i - 1]
}

/** Rubrica a due colonne (elenco e scheda affiancati) da 1360 px: sotto, la scheda resta un pannello laterale. */
export const SPLIT_FROM = 1360
export const isSplit = (width: number) => width >= SPLIT_FROM
