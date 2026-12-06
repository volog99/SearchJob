// Coda dei salvataggi delle Impostazioni (regole 60/62/63): uno alla volta, solo la voce toccata.
// «Salvato» compare a coda vuota e con l'ultima risposta OK; una risposta vecchia non tocca la cache.

export type QueueState =
  | { kind: "saving" }
  | { kind: "saved" }
  | { kind: "error"; reason: string; retry: () => void }

type Body = Record<string, unknown>

const MERGED = new Set([
  "portals",
  "notify_events",
  "criteria_levels",
  "reliability_levels",
]) // dizionari uniti anche sul server

const isDict = (v: unknown): v is Body =>
  typeof v === "object" && v !== null && !Array.isArray(v)

/** Applica un salvataggio ai dati in cache (aggiornamento ottimista), unendo i dizionari. */
export function mergeSettings<T extends Body>(data: T, body: Body): T {
  const out: Body = { ...data }
  for (const [key, value] of Object.entries(body)) {
    const old = out[key]
    if (MERGED.has(key) && isDict(value) && isDict(old)) {
      const next: Body = { ...old }
      for (const [k, v] of Object.entries(value))
        next[k] = isDict(v) && isDict(old[k]) ? { ...old[k], ...v } : v
      out[key] = next
    } else out[key] = value
  }
  return out as T
}

export function createSaveQueue<R>({
  send,
  onState,
  onDone,
  reason = () => "Salvataggio non riuscito",
}: {
  send: (body: Body) => Promise<R>
  onState: (state: QueueState) => void
  onDone: (data: R) => void
  reason?: (err: unknown) => string
}) {
  const waiting: Body[] = []
  let running = false
  let failed: Body[] = []
  let lastError: unknown = null
  let latest: { data: R } | null = null

  async function run() {
    running = true
    while (waiting.length) {
      const body = waiting.shift() as Body
      try {
        latest = { data: await send(body) }
      } catch (err) {
        failed.push(body)
        lastError = err
      }
    }
    running = false
    if (latest) onDone(latest.data) // solo la risposta più recente arriva alla cache
    latest = null
    if (failed.length) {
      const again = failed
      failed = []
      onState({
        kind: "error",
        reason: reason(lastError),
        retry: () => {
          for (const b of again) push(b)
        },
      })
    } else onState({ kind: "saved" })
  }

  function push(body: Body) {
    waiting.push(body)
    onState({ kind: "saving" })
    if (!running) void run()
  }

  return { push }
}
