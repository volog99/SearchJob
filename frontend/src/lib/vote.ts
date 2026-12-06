// Voto da 1 a 10 derivato dal punteggio 0-100 (spec ridisegno §3.2). Uguale a `jobs/vote.py` del backend:
// floor(score/10 + 0.5) tra 1 e 10, «metà in su» (65 → 7, 64 → 6).
export const VOTE_LABELS = [
  "Da evitare",
  "Pessimo",
  "Scarso",
  "Debole",
  "Sufficiente",
  "Discreto",
  "Buono",
  "Molto buono",
  "Ottimo",
  "Eccellente",
] as const

export const DEFAULT_VOTE_THRESHOLD = 7

export function voteFromScore(score: number | null | undefined): number {
  if (score == null || Number.isNaN(score)) return 1
  return Math.max(1, Math.min(10, Math.floor(score / 10 + 0.5)))
}

/** Il punteggio più basso che ha almeno quel voto (voto 7 → 65). */
export function minScoreForVote(vote: number): number {
  return vote <= 1 ? 0 : Math.min(100, 10 * vote - 5)
}

/** Parola del voto («Buono»); un voto fuori da 1-10 si riporta nell'intervallo. */
export function voteLabel(vote: number): string {
  return VOTE_LABELS[Math.max(1, Math.min(10, Math.round(vote))) - 1]
}
