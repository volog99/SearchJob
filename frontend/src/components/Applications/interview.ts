// Colloquio (R8b, F31): i quattro tipi e i tre esiti con i nomi che vede l'utente, mai i codici del server.
export const KINDS = [
  ["rh", "Con le risorse umane"],
  ["tecnico", "Tecnico o pratico"],
  ["inglese", "In inglese"],
  ["gruppo", "Di gruppo"],
] as const
export type Kind = (typeof KINDS)[number][0]

export const OUTCOMES = [
  ["bene", "Bene"],
  ["cosi_cosi", "Così così"],
  ["male", "Male"],
] as const
export type Outcome = (typeof OUTCOMES)[number][0]

export const kindLabel = (kind: string | null | undefined) =>
  KINDS.find(([k]) => k === kind)?.[1] ?? null

export const isKind = (v: unknown): v is Kind => KINDS.some(([k]) => k === v)
export const isOutcome = (v: unknown): v is Outcome =>
  OUTCOMES.some(([o]) => o === v)
