import { expect, test } from "@playwright/test"

const CHANGE = {
  id: "d1",
  task: "Mostra la città accanto al titolo",
  status: "pronta",
  reason: null,
  files: ["frontend/src/routes/_layout/annunci.tsx"],
  diffstat: "1 file changed",
  suite_ok: true,
  suite_summary: "ok",
  restore_tag: null,
  log: [
    "Edit frontend/src/routes/_layout/annunci.tsx",
    "Bloccato Read: la cartella data/ non è accessibile",
  ],
  created_at: "2026-11-09T10:00:00Z",
  diff: null,
}

test("modifica proposta e applicata", async ({ page }) => {
  let status = "pronta"
  await page.route("**/api/v1/settings/dev-mode", (r) =>
    r.fulfill({ json: { enabled: true, available: true, reason: null } }),
  )
  await page.route("**/api/v1/dev-changes", (r) =>
    r.fulfill({ json: [{ ...CHANGE, status }] }),
  )
  await page.route("**/api/v1/dev-changes/d1/apply", (r) => {
    status = "applicata"
    return r.fulfill({
      json: {
        ...CHANGE,
        status,
        restore_tag: "ripristino-1",
        restarting: true,
      },
    })
  })
  await page.goto("/")
  await page.getByRole("button", { name: "Apri assistente" }).click()
  await page.getByRole("button", { name: "Modifica l'app" }).click()
  await expect(page.getByText("Test superati")).toBeVisible()
  await page.getByText("Cosa ha fatto l'agente").click()
  await expect(page.getByText("Bloccato Read")).toBeVisible()
  await page.getByRole("button", { name: "Applica" }).click()
  await page
    .getByTestId("conferma")
    .getByRole("button", { name: "Applica" })
    .click()
  await expect(
    page.getByText("Applicata: l'app si sta riavviando"),
  ).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Annulla la modifica" }),
  ).toBeVisible()
})

test("modalità non disponibile mostra il motivo", async ({ page }) => {
  await page.route("**/api/v1/settings/dev-mode", (r) =>
    r.fulfill({
      json: {
        enabled: false,
        available: false,
        reason:
          "Serve una copia git del progetto (avvio da sorgente, non da Docker)",
      },
    }),
  )
  await page.goto("/settings/avanzate")
  await expect(page.getByText("Serve una copia git del progetto")).toBeVisible()
  await expect(page.getByLabel("Modalità sviluppatore")).toBeDisabled()
})
