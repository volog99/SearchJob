import { beforeEach, expect, test } from "bun:test"

import { autoLoginAllowed, noteRejected } from "@/lib/sessionRejected"

const data = new Map<string, string>()
globalThis.sessionStorage = {
  getItem: (k: string) => data.get(k) ?? null,
  setItem: (k: string, v: string) => void data.set(k, v),
} as Storage

beforeEach(() => data.clear())

test("sessione scaduta una volta: l'accesso automatico la rinnova", () => {
  noteRejected(1_000_000)
  expect(autoLoginAllowed(1_000_100)).toBe(true)
})

test("rifiutata di nuovo subito dopo: niente accesso automatico, fino a un minuto", () => {
  noteRejected(1_000_000)
  noteRejected(1_003_000)
  expect(autoLoginAllowed(1_003_100)).toBe(false)
  expect(autoLoginAllowed(1_063_001)).toBe(true)
})

test("due scadenze lontane non sono un ciclo", () => {
  noteRejected(1_000_000)
  noteRejected(2_000_000)
  expect(autoLoginAllowed(2_000_100)).toBe(true)
})
