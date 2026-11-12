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
