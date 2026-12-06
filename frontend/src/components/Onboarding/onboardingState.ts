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
