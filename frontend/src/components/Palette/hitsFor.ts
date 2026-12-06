// Risultati del server mostrati solo se sono della query che si sta scrivendo (la palette tiene i dati vecchi
// mentre arrivano i nuovi: senza questo, «assistente» + Invio aprirebbe un risultato di «ass»).
export function hitsFor<T>(
  typed: string,
  query: string,
  isPlaceholder: boolean,
  data: T | undefined,
): T | undefined {
  const t = typed.trim()
  if (t.length < 2 || t !== query.trim() || isPlaceholder) return undefined
  return data
}
