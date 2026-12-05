// I POST che calcolano ciò che manca (tragitto, confronto offerte) partono da soli: non sono azioni dell'utente.
import { describe, expect, test } from "bun:test"
import type { AxiosInstance, AxiosResponse } from "axios"

import { ActionsService } from "../../src/client"
import { installActionLog } from "../../src/lib/actionLog"

function logged(url: string): boolean {
  let onResponse: (r: AxiosResponse) => unknown = () => {}
  installActionLog({
    interceptors: {
      response: {
        use: (ok: typeof onResponse) => {
          onResponse = ok
        },
      },
    },
  } as unknown as AxiosInstance)
  const original = ActionsService.logAction
  let called = false
  ActionsService.logAction = (() => {
    called = true
    return Promise.resolve({ data: { outcome: "ok" } })
  }) as never
  onResponse({ config: { method: "post", url }, status: 200 } as AxiosResponse)
  ActionsService.logAction = original
  return called
}

describe("registro delle azioni", () => {
  test("i calcoli automatici non si registrano", () => {
    expect(logged("/api/v1/profiles/p/jobs/j/commute")).toBe(false)
    expect(logged("/api/v1/profiles/p/offers/compare?ids=a&ids=b")).toBe(false)
  })

  test("le azioni vere restano registrate", () => {
    for (const url of [
      "/api/v1/profiles/p/jobs",
      "/api/v1/profiles/p/jobs/compare",
      "/api/v1/profiles/p/jobs/j/attachments",
      "/api/v1/applications/a/offer/draft",
    ])
      expect(logged(url)).toBe(true)
  })
})
