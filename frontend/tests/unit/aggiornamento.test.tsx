// Aggiornamento con un clic (spec otto funzioni §2.7): avviso in alto e scheda in Impostazioni → Sistema.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import type { UpdateStatus } from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { mountInRouter } from "./router"

type Banner = typeof import("../../src/components/Common/UpdateBanner")
type Card = typeof import("../../src/components/Settings/UpdateCard")
let UpdateBannerView: Banner["UpdateBannerView"]
let UpdateDetails: Card["UpdateDetails"]

beforeAll(async () => {
  registerDom()
  UpdateBannerView = (await import("../../src/components/Common/UpdateBanner"))
    .UpdateBannerView
  UpdateDetails = (await import("../../src/components/Settings/UpdateCard"))
    .UpdateDetails
})
afterAll(unregisterDom)

const base: UpdateStatus = {
  enabled: true,
  available: false,
  can_update: false,
  behind: 0,
  commits: [],
  problem: null,
  checked_at: "2026-12-03T09:00:00Z",
  failed_at: null,
  updating: false,
}
const nuova: UpdateStatus = {
  ...base,
  available: true,
  can_update: true,
  behind: 12,
  commits: ["Nuova fonte di annunci", "Correzione del CV"],
}

async function banner(status: UpdateStatus | undefined) {
  return mountInRouter(
    <UpdateBannerView status={status} onDismiss={() => {}} />,
  )
}

async function details(status: UpdateStatus, admin = true) {
  return mountInRouter(
    <UpdateDetails
      status={status}
      admin={admin}
      onCheck={() => {}}
      onApply={() => {}}
      checking={false}
      applying={false}
    />,
  )
}

const buttons = (el: Element) =>
  [...el.querySelectorAll("button")].map((b) => b.textContent?.trim())

describe("avviso di aggiornamento", () => {
  test("versione nuova → avviso con il collegamento a Sistema", async () => {
    const m = await banner(nuova)
    const el = m.container.querySelector("[data-slot=update-banner]")
    expect(el?.textContent).toContain("C'è una versione nuova di SearchJob")
    expect(el?.querySelector("a")?.getAttribute("href")).toBe(
      "/settings/sistema",
    )
  })

  test("aggiornamento non riuscito → avviso con data e «Chiudi»", async () => {
    const m = await banner({ ...base, failed_at: "2026-12-03T10:00:00" })
    const el = m.container.querySelector("[data-slot=update-banner]")
    expect(el?.textContent).toContain("Aggiornamento non riuscito")
    expect(el?.textContent).toContain("versione di prima")
    expect(el?.textContent).toContain("03/12/2026")
    expect(buttons(m.container)).toEqual(["Chiudi"])
  })

  test("niente di nuovo, stato assente o aggiornamento in corso → niente", async () => {
    for (const s of [base, undefined, { ...nuova, updating: true }]) {
      const m = await banner(s)
      expect(m.container.querySelector("[data-slot=update-banner]")).toBeNull()
    }
  })
})

describe("scheda Aggiornamenti", () => {
  test("elenca i titoli, quanti ne mancano e offre «Aggiorna»", async () => {
    const m = await details(nuova)
    const items = [...m.container.querySelectorAll("li")].map(
      (li) => li.textContent,
    )
    expect(items).toEqual([
      "Nuova fonte di annunci",
      "Correzione del CV",
      "e altre 10",
    ])
    expect(m.container.textContent).toContain("12 modifiche")
    expect(buttons(m.container)).toEqual(["Aggiorna", "Controlla ora"])
  })

  test("modifiche locali → il motivo è scritto e «Aggiorna» è spento", async () => {
    const problem = "Ci sono modifiche locali ai file di SearchJob."
    const m = await details({ ...nuova, can_update: false, problem })
    expect(m.container.textContent).toContain(problem)
    const aggiorna = [...m.container.querySelectorAll("button")].find((b) =>
      b.textContent?.includes("Aggiorna"),
    )
    expect(aggiorna?.disabled).toBe(true)
  })

  test("senza Avvia SearchJob.bat spiega perché e non mostra pulsanti", async () => {
    const problem = "Funziona quando SearchJob parte da «Avvia SearchJob.bat»."
    const m = await details({ ...base, enabled: false, problem })
    expect(m.container.textContent).toContain(problem)
    expect(buttons(m.container)).toEqual([])
  })

  test("aggiornato; chi non è amministratore non vede i pulsanti", async () => {
    const m = await details(base, false)
    expect(m.container.textContent).toContain("SearchJob è aggiornato")
    expect(buttons(m.container)).toEqual([])
  })
})
