// Lettura dello stato in alto. Un 401 si gestisce qui: il gestore globale delle richieste cancellerebbe il token
// (anche nella finestra principale) e porterebbe questa alla pagina di accesso.
import { AxiosError } from "axios"

import { MonitorService } from "@/client"
import { autoLogin } from "@/hooks/useAuth"

const read = async () => (await MonitorService.monitorStatus()).data

const codeOf = (error: unknown) =>
  error instanceof AxiosError ? error.response?.status : 0

export async function readStatus() {
  try {
    return await read()
  } catch (error) {
    const code = codeOf(error)
    // utente unico: token nuovo senza password, poi si rilegge una volta sola
    if (code === 401 && (await autoLogin())) return retry()
    if (code === 401 || code === 403) return "negato" as const
    throw error
  }
}

async function retry() {
  try {
    return await read()
  } catch (error) {
    const code = codeOf(error)
    if (code === 401 || code === 403) return "negato" as const
    // mai l'errore di axios: dopo un accesso riuscito nessun 401 deve arrivare al gestore globale
    throw new Error("Stato del monitor non letto")
  }
}
