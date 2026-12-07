// Finestra del monitor (spec 2026-12-05-monitor): eventi veri del bus, pubblicati dalla rotta di sviluppo.
import { expect, type Page, test } from "@playwright/test"

import { monitorDemo } from "./utils/privateApi"
import { newProfile } from "./utils/profiles"

// il buffer è del server: un test che azzera non deve girare insieme agli altri di questo file
test.describe.configure({ mode: "serial" })

// solo lettere: lo schema toglie i numeri lunghi dal nome di una fonte
const unique = () =>
  `Prova ${Array.from({ length: 8 }, () => "abcdefghij"[Math.floor(Math.random() * 10)]).join("")}`

async function openMonitor(page: Page) {
  await page.goto("/")
  const entry = page.getByRole("button", { name: "Monitor", exact: true })
  await entry.waitFor()
  const opened = page.waitForEvent("popup")
  await entry.click()
  const popup = await opened
  await popup.waitForURL(/\/monitor$/)
  await popup.getByRole("heading", { name: "Monitor SearchJob" }).waitFor()
  await expect(popup.getByTestId("monitor-stato")).toContainText(
    "Server: collegato",
  )
  return popup
}

const group = (popup: Page, label: string) =>
  popup.getByTestId("monitor-gruppo").filter({ hasText: label })

test("la voce apre la finestra: gruppi, esiti, dettaglio e filtri", async ({
  page,
}) => {
  const popup = await openMonitor(page)
  await expect(popup.locator("[data-slot='sidebar']")).toHaveCount(0)
  const ok = unique()
  const bad = unique()
  await monitorDemo("base", ok)
  await monitorDemo("errore", bad) // arrivati a finestra aperta

  const work = group(popup, ok)
  await expect(work).toContainText("Analisi di un documento")
  await expect(work).toContainText("Documento: Carta d'identità")
  await expect(work).toContainText(`Fonte ${ok} · 34 annunci`)
  await expect(work).toContainText("sul PC · qwen3")
  await expect(work).toContainText("fatto")
  await expect(group(popup, bad)).toContainText("errore")
  await expect(group(popup, bad)).toContainText("rete")

  await expect(work).not.toContainText("token")
  await work.getByRole("button", { name: /qwen3/ }).click()
  await expect(work).toContainText("1.820 + 410 token")

  await popup.getByRole("button", { name: "Errori", exact: true }).click()
  await expect(group(popup, bad)).toBeVisible()
  await expect(group(popup, ok)).toHaveCount(0)
  await popup.getByRole("button", { name: "AI", exact: true }).click()
  // tolte le righe delle fonti il gruppo non ha più il nome unico: si cerca per il modello
  await expect(popup.getByTestId("monitor-elenco")).not.toContainText(ok)
  await expect(group(popup, "sul PC · qwen3").last()).toBeVisible()
  await popup.getByRole("button", { name: "Fonti", exact: true }).click()
  await expect(work).toContainText(`Fonte ${ok}`)
  await expect(work).not.toContainText("qwen3")

  // di nuovo la voce: la stessa finestra, senza ricaricarla
  await page.getByRole("button", { name: "Monitor", exact: true }).click()
  await expect(
    popup.getByRole("button", { name: "Fonti", exact: true }),
  ).toHaveAttribute("aria-pressed", "true")
  expect(page.context().pages()).toHaveLength(2)
})

test("ripresa dopo la chiusura del flusso senza doppioni, poi azzera", async ({
  page,
}) => {
  test.slow() // il server chiude il flusso dopo 25 s
  const popup = await openMonitor(page)
  const first = unique()
  await monitorDemo("errore", first)
  await expect(group(popup, first)).toHaveCount(1)

  await popup.waitForRequest(
    (r) =>
      r.url().includes("/monitor/stream") && !!r.headers()["last-event-id"],
    { timeout: 40_000 },
  )
  const second = unique()
  await monitorDemo("errore", second)
  await expect(group(popup, second)).toHaveCount(1)
  await expect(group(popup, first)).toHaveCount(1)
  await expect(popup.getByText("Mi ricollego…")).toHaveCount(0)

  await monitorDemo("azzera")
  await expect(group(popup, first)).toHaveCount(0)
  const third = unique()
  await monitorDemo("errore", third)
  await expect(group(popup, third)).toHaveCount(1)
  await expect(group(popup, second)).toHaveCount(0)
})

test("uscita nella pagina principale: la finestra si svuota", async ({
  page,
}) => {
  const popup = await openMonitor(page)
  const label = unique()
  await monitorDemo("errore", label)
  await expect(group(popup, label)).toHaveCount(1)
  // utente unico: la pagina principale non deve rientrare da sola mentre si guarda la finestra
  await page.route("**/api/v1/login/auto", (route) =>
    route.fulfill({ status: 404, json: { detail: "spento" } }),
  )
  await page.evaluate(() => localStorage.removeItem("access_token"))
  await expect(popup.getByRole("alert")).toContainText("si è fermato")
  await expect(popup.getByRole("link", { name: "Accedi" })).toBeVisible()
  await expect(popup.getByTestId("monitor-gruppo")).toHaveCount(0)
})

test("un lavoro vero senza AI: lettura di un documento col tipo, senza nome del file", async ({
  page,
}) => {
  const popup = await openMonitor(page)
  await newProfile(page, `Monitor ${Date.now()}`)
  const secret = unique().replace(" ", "-")
  // testo finto di un documento d'identità: si riconosce sul PC, senza AI né rete
  await page.getByTestId("file-input").setInputFiles({
    name: `${secret}.txt`,
    mimeType: "text/plain",
    buffer: Buffer.from(
      `REPUBBLICA ITALIANA\nCARTA DI IDENTITA\nCognome ${secret}\n`,
    ),
  })
  const read = group(popup, "Documento: Carta d'identità").filter({
    hasText: "Lettura di un documento",
  })
  await expect(read.last()).toBeVisible({ timeout: 20_000 })
  await expect(popup.getByTestId("monitor-elenco")).not.toContainText(secret)
})

test("chi non è amministratore non ha la voce e /monitor lo rimanda", async ({
  page,
}) => {
  await page.route("**/api/v1/users/me", async (route) => {
    const response = await route.fetch()
    await route.fulfill({
      response,
      json: { ...(await response.json()), is_superuser: false },
    })
  })
  await page.goto("/")
  await page.getByRole("link", { name: "Impostazioni" }).waitFor()
  await expect(
    page.getByRole("button", { name: "Monitor", exact: true }),
  ).toHaveCount(0)
  await page.goto("/monitor")
  await page.waitForURL(/\/$/)
})

test("a 420×600 nulla è tagliato e senza eventi lo dice", async ({ page }) => {
  const popup = await openMonitor(page)
  await popup.setViewportSize({ width: 420, height: 600 })
  await monitorDemo("azzera")
  await expect(popup.getByTestId("monitor-elenco")).toContainText(
    "Ancora nessun evento",
  )
  const label = unique()
  await monitorDemo("base", label)
  await expect(group(popup, label)).toBeVisible()
  const cut = await popup.evaluate(() =>
    [...document.querySelectorAll<HTMLElement>("main *")]
      .filter(
        (e) =>
          !e.title &&
          !e.classList.contains("sr-only") &&
          getComputedStyle(e).overflowX === "hidden" &&
          e.scrollWidth > e.clientWidth,
      )
      .map((e) => e.textContent),
  )
  expect(cut).toEqual([])
})
