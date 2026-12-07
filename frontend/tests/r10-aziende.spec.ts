// R10(a): Contatti a due colonne (1366 px) e filtro della pagina Aziende su tutte le linguette.
import { expect, test } from "@playwright/test"

const company = (id: string, name: string, municipality: string) => ({
  company: {
    id,
    profile_id: "p",
    name,
    domain: `${id}.it`,
    municipality,
    found_by: ["osm"],
  },
  excluded: null,
  contacts: [
    { id: `k${id}`, company_id: id, kind: "email", value: `hr@${id}.it` },
  ],
  score: null,
  summary: "",
})

test("contatti a due colonne: cambiare riga con campi non salvati chiede conferma", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1366, height: 768 })
  const ts = Date.now()
  const a = `R10 Alfa ${ts}`
  const b = `R10 Beta ${ts}`
  await page.goto("/contatti")
  for (const [name, mail] of [
    [a, `alfa.${ts}@ditta-finta.it`],
    [b, `beta.${ts}@ditta-finta.it`],
  ]) {
    await page.getByRole("button", { name: "Aggiungi contatto" }).click()
    // nel dialogo: a due colonne la scheda ha già i suoi campi «Nome» ed «Email»
    const add = page.getByRole("dialog")
    await add.getByLabel("Nome").fill(name)
    await add.getByLabel("Email").fill(mail)
    await add.getByRole("button", { name: "Salva", exact: true }).click()
    await expect(page.getByRole("row", { name })).toBeVisible()
  }
  await page.getByPlaceholder("Cerca nome, azienda, email…").fill(`${ts}`)
  const aside = page.getByRole("complementary", {
    name: "Contatto selezionato",
  })
  await page.getByRole("row", { name: a }).click()
  await expect(aside.getByRole("heading", { name: a })).toBeVisible()
  // elenco e scheda stanno insieme: niente pannello laterale
  await expect(page.getByRole("dialog")).toHaveCount(0)
  // i campi si aprono con «Modifica»: prima si legge soltanto
  await expect(aside.getByLabel("Ruolo")).toHaveCount(0)
  await aside.getByRole("button", { name: "Modifica" }).click()
  const role = aside.getByLabel("Ruolo")
  await role.fill("Responsabile magazzino")
  await page.getByRole("row", { name: b }).click()
  await expect(page.getByRole("alertdialog")).toContainText("non salvate")
  await page.getByRole("button", { name: "Annulla" }).click()
  await expect(aside.getByRole("heading", { name: a })).toBeVisible()
  await expect(role).toHaveValue("Responsabile magazzino")
  // un filtro che toglie dall'elenco il contatto in modifica non cambia la scheda sotto le mani
  await page.getByPlaceholder("Cerca nome, azienda, email…").fill(b)
  await expect(page.getByRole("row", { name: a })).toHaveCount(0)
  await expect(aside.getByRole("heading", { name: a })).toBeVisible()
  await expect(role).toHaveValue("Responsabile magazzino")
  await page.getByRole("row", { name: b }).click()
  await page.getByRole("button", { name: "Esci senza salvare" }).click()
  await expect(aside.getByRole("heading", { name: b })).toBeVisible()
  // chiave-valore: l'email è nel riepilogo, «Copia» è un'icona
  await expect(aside.getByTestId("contatto-riepilogo")).toContainText(
    `beta.${ts}@ditta-finta.it`,
  )
  await expect(
    aside.getByRole("button", { name: "Copia l'email" }),
  ).toBeVisible()
})

test("aziende: il filtro vale su tutte le linguette e il numero dice «N di M»", async ({
  page,
}) => {
  await page.route("**/api/v1/companies/sectors", (r) =>
    r.fulfill({ json: [{ key: "logistica", nome: "Logistica e magazzino" }] }),
  )
  await page.route("**/api/v1/profiles/*/companies", (r) =>
    r.fulfill({
      json: [
        company("a", "Logistica Rossi", "Bergamo"),
        company("b", "Magazzini Verdi", "Brescia"),
        company("c", "Bar Centrale", "Lecco"),
      ],
    }),
  )
  await page.route("**/api/v1/profiles/*/outreach", (r) =>
    r.fulfill({
      json: [
        {
          id: "o1",
          company_id: "a",
          profile_id: "p",
          status: "draft",
          recipient: "hr@a.it",
          letter: "Gentile Logistica Rossi",
        },
        {
          id: "o2",
          company_id: "c",
          profile_id: "p",
          status: "manual",
          channel: "manual",
        },
      ],
    }),
  )
  await page.goto("/aziende?tab=trova")
  const trova = page.getByRole("tab", { name: /Trova/ })
  await trova.waitFor()
  await expect(trova).toContainText("3")
  const filter = page.getByLabel("Filtra le aziende")
  await filter.fill("rossi")
  await expect(trova).toContainText("1 di 3")
  await expect(page.getByRole("tab", { name: /Da inviare/ })).toContainText(
    "1 di 1",
  )
  const mano = page.getByRole("tab", { name: /Da contattare a mano/ })
  await expect(mano).toContainText("0 di 1")
  // il campo resta visibile anche fuori da «Trova»
  await mano.click()
  await expect(filter).toBeVisible()
  await expect(
    page.getByText("Nessuna azienda da contattare a mano con «rossi»"),
  ).toBeVisible()
  await filter.fill("")
  await expect(mano).toContainText("1")
  await expect(page.getByTestId("da-contattare-a-mano")).toBeVisible()
})
