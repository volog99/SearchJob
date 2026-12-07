import {
  type QueryClient,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query"
import { useSyncExternalStore } from "react"
import {
  type AppSettings,
  type AppSettingsIn,
  AppSettingsService,
} from "@/client"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import { createSaveQueue, mergeSettings } from "./saveQueue"
import { announceSaved } from "./settingsLog"

// Stato del salvataggio in alto a destra (spec §8.1): «Salvato» solo dopo la risposta del server (regola 62).
export type SaveState =
  | { kind: "idle" }
  | { kind: "saving" }
  | { kind: "saved" }
  | { kind: "error"; reason: string; retry: () => void }

let current: SaveState = { kind: "idle" }
const listeners = new Set<() => void>()

export function setSaveState(next: SaveState) {
  current = next
  for (const l of listeners) l()
}

export function useSaveState(): SaveState {
  return useSyncExternalStore(
    (l) => {
      listeners.add(l)
      return () => listeners.delete(l)
    },
    () => current,
  )
}

export function errorReason(err: unknown): string {
  return errorText(err, "Connessione non riuscita")
}

export const APP_SETTINGS_KEY = [K.appSettings]

/** Impostazioni dell'app con salvataggio automatico campo per campo. */
export function useAppSettings() {
  const queryClient = useQueryClient()
  const query = useQuery({
    queryKey: APP_SETTINGS_KEY,
    queryFn: () => AppSettingsService.readAppSettings().then((r) => r.data),
  })
  return {
    data: query.data as AppSettings | undefined,
    save: (body: Record<string, unknown>) => {
      // subito a schermo (ottimista), poi in coda: uno alla volta, solo la voce toccata
      queryClient.setQueryData<AppSettings>(APP_SETTINGS_KEY, (old) =>
        old ? mergeSettings(old, body) : old,
      )
      unannounced.push(body)
      queueFor(queryClient).push(body)
    },
  }
}

const unannounced: Record<string, unknown>[] = []

let queue: {
  client: QueryClient
  push: (body: Record<string, unknown>) => void
} | null = null

function queueFor(client: QueryClient) {
  if (queue?.client !== client) {
    const q = createSaveQueue({
      send: (body) =>
        AppSettingsService.putAppSettings({ body: body as AppSettingsIn }).then(
          (r) => r.data as AppSettings,
        ),
      onState: (state) => {
        setSaveState(state)
        // non salvato: si rilegge dal server, mai un valore che il server non ha
        if (state.kind === "error")
          client.invalidateQueries({ queryKey: APP_SETTINGS_KEY })
      },
      onDone: (data) => {
        client.setQueryData(APP_SETTINGS_KEY, data)
        const sent = Object.assign({}, ...unannounced.splice(0))
        void announceSaved(sent, client)
      },
      reason: errorReason,
    })
    queue = { client, push: q.push }
  }
  return queue
}
