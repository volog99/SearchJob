// Stato locale del giro iniziale (F5): una volta partito, il wizard resta a schermo fino a «Fine»,
// anche se la rilettura dello stato (cambio di scheda) dice che la cassaforte è già pronta.
import { useSyncExternalStore } from "react"

let active = false
const listeners = new Set<() => void>()
const emit = () => {
  for (const l of listeners) l()
}

export const isOnboarding = () => active
export function startOnboarding() {
  if (active) return
  active = true
  emit()
}
export function endOnboarding() {
  if (!active) return
  active = false
  emit()
}

export function useOnboarding() {
  return useSyncExternalStore((l) => {
    listeners.add(l)
    return () => listeners.delete(l)
  }, isOnboarding)
}

type VaultData = { initialized?: boolean; unlocked?: boolean }

/** Cosa mostra la guardia della cassaforte. */
export function vaultView({
  data,
  isError = false,
  user,
  onboarding = isOnboarding(),
  firstRun = false,
}: {
  data?: VaultData | null
  isError?: boolean
  user?: { is_superuser?: boolean } | null
  onboarding?: boolean
  /** Giro iniziale non ancora fatto (cassaforte aperta da sola, senza master password: spec 2026-11-12). */
  firstRun?: boolean
}) {
  if (onboarding && user?.is_superuser) return "wizard"
  if (firstRun && user?.is_superuser && data?.initialized) return "wizard"
  if (isError) return "error"
  if (!data) return "loading"
  if (!data.initialized) {
    if (!user) return "loading"
    return user.is_superuser ? "wizard" : "wait"
  }
  return data.unlocked ? "app" : "unlock"
}

export const FIRST_PROFILE = "Il mio profilo" // nome provvisorio: il passo «I dati letti» lo cambia

/** Crea il profilo provvisorio del primo avvio. Se il nome c'è già (un giro interrotto, un'altra scheda) prova
 * «Il mio profilo 2», «… 3»: mai il profilo di un altro giro, che potrebbe avere già i suoi documenti. */
export async function createFirstProfile(
  create: (name: string) => Promise<string | undefined>,
  tries = 5,
): Promise<string | undefined> {
  let last: unknown
  for (let n = 1; n <= tries; n++) {
    try {
      return await create(n === 1 ? FIRST_PROFILE : `${FIRST_PROFILE} ${n}`)
    } catch (e) {
      last = e
    }
  }
  throw last
}

export type StepId = "vault" | "cv" | "ai" | "choice" | "data" | "wishes"

/** I passi del giro, in ordine (R7b): il CV si legge sul PC prima della scelta dell'AI. La password solo se la
 * cassaforte non si è aperta da sola; la scelta del modello solo se c'è un modello da scegliere. */
export function stepOrder({
  vaultReady,
  withChoice,
}: {
  vaultReady: boolean
  withChoice: boolean
}): StepId[] {
  return [
    ...(vaultReady ? [] : ["vault" as const]),
    "cv",
    "ai",
    ...(withChoice ? ["choice" as const] : []),
    "data",
    "wishes",
  ]
}

type Read = {
  name?: string | null
  email?: string | null
  phone?: string | null
}
export type ReadForm = { name: string; email: string; phone: string }

/** Il modulo «I dati letti» parte da ciò che si è letto sul PC; `read` dice quali campi vengono dal CV. */
export function readFormStart(read: Read | undefined): ReadForm & {
  read: (keyof ReadForm)[]
} {
  const keys = ["name", "email", "phone"] as const
  return {
    name: read?.name ?? "",
    email: read?.email ?? "",
    phone: read?.phone ?? "",
    read: keys.filter((k) => Boolean(read?.[k])),
  }
}

/** Il corpo per i dati personali: solo i campi scritti, spazi tolti (nessun campo è obbligatorio). */
export function basicsBody(form: ReadForm): Partial<ReadForm> {
  const out: Partial<ReadForm> = {}
  for (const k of ["name", "email", "phone"] as const) {
    const v = form[k].trim()
    if (v) out[k] = v
  }
  return out
}

/** La barra del primo avvio ha sempre 4 segmenti (come nel prototipo): CV, AI, dati, cosa cerchi. La password sta
 * prima dei 4 passi; la scelta del modello fa parte del passo dell'AI. */
export function progressOf(step: StepId): {
  filled: number
  total: 4
  label: string
} {
  if (step === "vault")
    return { filled: 0, total: 4, label: "prima di cominciare" }
  const filled = { cv: 1, ai: 2, choice: 2, data: 3, wishes: 4 }[step]
  return { filled, total: 4, label: `passo ${filled} di 4` }
}

/** Il passo prima di questo, per «Indietro»: la password non si rifà, quindi il CV (o il primo passo) non ha un
 * passo indietro. */
export function previousStep(order: StepId[], step: StepId): StepId | null {
  const before = order[order.indexOf(step) - 1]
  return before && before !== "vault" ? before : null
}

/** L'indirizzo di casa, facoltativo, nei dati personali: vuoto = niente da salvare. */
export function addressBody(address: string): {
  location?: { address: string }
} {
  const a = address.trim()
  return a ? { location: { address: a } } : {}
}
