// Gestore globale degli errori delle richieste (QueryCache / MutationCache).
// 401 = sessione non valida: si esce. Ogni altro errore diventa un avviso in italiano.
import type { Mutation, Query } from "@tanstack/react-query"
import { AxiosError } from "axios"
import { toast } from "sonner"

import { reportNetworkError, reportServerError } from "@/hooks/useOnline"
import { markErrorShown } from "@/lib/notices"
import { noteRejected } from "@/lib/sessionRejected"
import { extractErrorMessage } from "@/utils"

// rete assente o server irraggiungibile (502/503/504) ripetuto → striscia «Senza connessione».
// Un 500 di una singola pagina non è «senza connessione»: resta un avviso o un riquadro con «Riprova».
function reportConnection(error: Error) {
  if (!(error instanceof AxiosError)) return
  if (!error.response) return reportNetworkError()
  if ([502, 503, 504].includes(error.response.status)) reportServerError()
}

// `meta: { errorToast: false }` = l'errore è già mostrato nella pagina, niente avviso
type ApiMeta = { errorToast?: boolean }

declare module "@tanstack/react-query" {
  interface Register {
    queryMeta: ApiMeta
    mutationMeta: ApiMeta
  }
}

export function isSessionExpired(error: unknown): boolean {
  return error instanceof AxiosError && error.response?.status === 401
}

// un errore 4xx non cambia riprovando: si ritenta solo se il server o la rete sono giù
export function shouldRetry(failureCount: number, error: Error): boolean {
  const status = error instanceof AxiosError ? error.response?.status : 0
  if (status && status >= 400 && status < 500) return false
  return failureCount < 1 // un solo nuovo tentativo: l'errore compare in ~1 s, non dopo 8 (G7)
}

// una pagina conta il rifiuto una volta sola, anche con dieci richieste rifiutate insieme
let counted = false
let leaving = false

function logout() {
  localStorage.removeItem("access_token")
  if (leaving || window.location.pathname === "/login") return
  leaving = true
  // l'utente può annullare l'uscita (confirmClose): dopo un po' un 401 deve poter riprovare
  setTimeout(() => {
    leaving = false
  }, 3_000)
  if (!counted) noteRejected()
  counted = true
  window.location.href = "/login"
}

function notify(title: string, error: Error) {
  const description = extractErrorMessage(error)
  const id = `${title}:${description}` // stesso messaggio = stesso avviso: dieci richieste fallite non fanno dieci avvisi
  markErrorShown(Date.now(), { id, description })
  toast.error(title, { description, id })
}

export function onQueryError(
  error: Error,
  query: Query<unknown, unknown, unknown>,
) {
  if (isSessionExpired(error)) return logout()
  reportConnection(error)
  if (query.meta?.errorToast === false) return
  notify("Impossibile caricare i dati", error)
}

export function onMutationError(
  error: Error,
  _variables: unknown,
  _context: unknown,
  mutation: Mutation<unknown, unknown, unknown, unknown>,
) {
  if (isSessionExpired(error)) return logout()
  reportConnection(error)
  // un'azione con il suo onError mostra già l'avviso: niente doppioni
  if (mutation.options.onError || mutation.meta?.errorToast === false) return
  // sempre un avviso (F6): l'osservatore delle azioni (ActionWatcher) lo completa con «Indaga», senza doppioni
  notify("Operazione non riuscita", error)
}
