// Ricerche salvate negli Annunci (spec otto funzioni §2.3): filtri nell'URL, salva, apri, rinomina, elimina.
import { expect, test } from "@playwright/test"

test("filtri nell'URL e ricerca salvata con rinomina ed eliminazione", async ({
  page,
}) => {
  const name = `Prova ${Date.now()}`
  const word = `magazziniere${Date.now()}` // unico: non dipende da ricerche rimaste nel database di prova
  await page.goto("/annunci")
  const bar = page.getByRole("region", { name: "Filtri degli annunci" })
  await bar.getByLabel("Cerca").fill(word)
  await bar.getByLabel("Solo remoto").click()
  await expect(page).toHaveURL(new RegExp(`q=${word}`))
  await expect(page).toHaveURL(/remoto=true/)
  await page.reload() // i filtri restano
  await bar.getByLabel("Cerca").waitFor()
  await expect(bar.getByLabel("Cerca")).toHaveValue(word)

  await bar.getByRole("button", { name: "Salva ricerca" }).click()
  await page.getByRole("dialog").getByLabel("Nome").fill(name)
  await page.getByRole("dialog").getByRole("button", { name: "Salva" }).click()
  const tabs = page.getByRole("navigation", { name: "Ricerche salvate" })
  const tab = tabs.getByRole("button", { name, exact: true })
  await expect(tab).toHaveAttribute("aria-current", "true") // stessi filtri dell'URL

  await bar.getByRole("button", { name: "Azzera" }).click()
  await expect(bar.getByLabel("Cerca")).toHaveValue("")
  await expect(tab).not.toHaveAttribute("aria-current", "true")
  await tab.click() // riapre i filtri salvati
  await expect(bar.getByLabel("Cerca")).toHaveValue(word)

  await tabs.getByRole("button", { name: `Azioni per «${name}»` }).click()
  await page.getByRole("menuitem", { name: "Rinomina" }).click()
  await page.getByRole("dialog").getByLabel("Nome").fill(`${name} bis`)
  await page.getByRole("dialog").getByRole("button", { name: "Salva" }).click()
  await expect(
    tabs.getByRole("button", { name: `${name} bis`, exact: true }),
  ).toBeVisible()

  await tabs.getByRole("button", { name: `Azioni per «${name} bis»` }).click()
  await page.getByRole("menuitem", { name: "Elimina" }).click()
  await expect(tabs.getByText(`${name} bis`)).toHaveCount(0) // il test non lascia dati
})
