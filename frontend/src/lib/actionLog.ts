// Controllo di ogni azione (spec Fase 9 §M): dopo ogni POST/PUT/PATCH/DELETE si registra l'esito; se non è
// riuscita, l'osservatore (`ActionWatcher`) mostra subito l'avviso con «Indaga». Un solo punto: l'intercettore axios.
import type { AxiosError, AxiosInstance, AxiosResponse } from "axios"

import { ActionsService } from "@/client"
import { errorText } from "./errorText"

export const ACTION_FAILED = "searchjob:action-failed"
const WRITE = new Set(["post", "put", "patch", "delete"])
// percorsi che non sono azioni dell'utente (o che creerebbero un giro): non si registrano
const SKIP = [
  /\/actions\//,
  /\/login\//,
  /\/notifications\//,
  /\/notes\/.*\/save/,
  // calcoli che la pagina chiede da sola quando il dato manca
  /\/jobs\/[^/]+\/commute$/,
  /\/offers\/compare/,
]

function activeProfile(): string | null {
  try {
    return localStorage.getItem("searchjob.activeProfile")
  } catch {
    return null
  }
}

function send(
  method: string,
  path: string,
  status: number | null,
  message?: string,
) {
  ActionsService.logAction({
    body: {
      method: method.toUpperCase(),
      path,
      status,
      message: message ?? null,
      profile_id: activeProfile(),
    },
  })
    .then((r) => {
      if (r.data && r.data.outcome !== "ok")
        window.dispatchEvent(new CustomEvent(ACTION_FAILED, { detail: r.data }))
    })
    .catch(() => {}) // il registro non deve mai disturbare l'utente
}

function relevant(method?: string, url?: string): url is string {
  return Boolean(
    method &&
      url &&
      WRITE.has(method.toLowerCase()) &&
      !SKIP.some((re) => re.test(url)),
  )
}

export function installActionLog(instance: AxiosInstance) {
  instance.interceptors.response.use(
    (response: AxiosResponse) => {
      const { method, url } = response.config
      if (relevant(method, url)) send(method as string, url, response.status)
      return response
    },
    (error: AxiosError<{ detail?: unknown; ask?: string }>) => {
      const { method, url } = error.config ?? {}
      const status = error.response?.status ?? null
      // 409 con `ask`: è la domanda di conferma all'utente, non un'azione non riuscita
      const question = status === 409 && Boolean(error.response?.data?.ask)
      if (status !== 401 && !question && relevant(method, url)) {
        // mai JSON grezzo nella campanella: la stessa frase in italiano dei messaggi della pagina
        send(method as string, url, status, errorText(error))
      }
      return Promise.reject(error)
    },
  )
}
