// Contatti come CRM (T15, spec connettori e carriera §2.6): «Chi conosco in questa azienda» nel dettaglio
// dell'annuncio con la bozza di segnalazione (invio solo dall'utente) e legame/frequenza nella scheda contatto.
import { expect, test } from "@playwright/test"

const ID = "44444444-4444-4444-4444-444444444444"
const JOB = {
  job: {
    id: ID,
    profile_id: "p",
    source: "manuale",
    url: null,
    status: "pronto",
    data: { title: "Magazziniere notturno", company: "Logistica Finta" },
  },
  match: {
    job_id: ID,
    profile_id: "p",
    score: 80,
    pros: [],
    gaps: [],
    scam_flags: [],
    excluded_reasons: [],
    status: "nuovo",
  },
}
const KNOWN = [
  {
    id: "c1",
    title: "Anna Finta",
    role: "Capo magazzino",
    company_name: "Logistica Finta",
    email: "anna@example.com",
    email_bounced: false,
    tie_strength: 3,
    last_contact: "2026-11-02T10:00:00Z",
  },
  {
    id: "c2",
    title: "Bruno Finto",
    role: null,
    company_name: "Logistica Finta",
    email: null,
    email_bounced: false,
    tie_strength: null,
    last_contact: null,
  },
]

test("annuncio: chi conosco in azienda, bozza di segnalazione e invio solo con «Invia»", async ({
  page,
}) => {
  let sends = 0
  let drafts = 0
  await page.route("**/api/v1/profiles/*/jobs", (r) =>
    r.fulfill({ json: [JOB] }),
  )
  await page.route("**/api/v1/profiles/*/jobs/*/known-contacts", (r) =>
    r.fulfill({ json: KNOWN }),
  )
  await page.route("**/api/v1/contacts/*/referral-draft", (r) => {
    drafts += 1
    return r.fulfill({
      json: { text: "Gentile Anna Finta,\n\nBozza di segnalazione di prova." },
    })
  })
  await page.route("**/api/v1/contacts/*/email", (r) => {
    sends += 1
    return r.fulfill({
      json: {
        id: "e1",
        contact_id: "c1",
        kind: "email_inviata",
        at: new Date().toISOString(),
      },
    })
  })
  // si controlla dopo la risposta, non entro 5 s da goto: sul runner Windows l'avvio può superarli (errore 319)
  const known = page.waitForResponse(
    "**/api/v1/profiles/*/jobs/*/known-contacts",
  )
  await page.goto(`/annunci?annuncio=${ID}`)
  await known
  const box = page.getByRole("region", {
    name: "Chi conosco in questa azienda",
  })
  await expect(box).toBeVisible()
  await expect(box.getByText("Capo magazzino · Legame stretto")).toBeVisible()
  const ask = box.getByRole("button", { name: "Chiedi una segnalazione" })
  await expect(ask).toHaveCount(2)
  await expect(ask.nth(1)).toBeDisabled() // Bruno non ha un'email: il motivo si legge, non solo al passaggio
  await expect(ask.nth(1)).toHaveAccessibleDescription("Senza email")
  await expect(box.getByText("Senza email")).toBeVisible()
  await ask.first().click()
  const dialog = page.getByRole("dialog", { name: "Chiedi una segnalazione" })
  await expect(dialog.getByLabel("Oggetto")).toHaveValue(
    "Segnalazione: Magazziniere notturno",
  )
  await dialog.getByRole("button", { name: "Bozza" }).click()
  await expect(dialog.getByLabel("Testo")).toHaveValue(/Bozza di segnalazione/)
  expect(drafts).toBe(1)
  expect(sends).toBe(0) // la bozza non parte da sola
  await dialog.getByRole("button", { name: "Invia" }).click()
  await expect(dialog).toHaveCount(0)
  expect(sends).toBe(1)
})

test("scheda contatto: forza del legame e «risentirsi ogni N settimane», anche vuoti", async ({
  page,
}) => {
  await page.goto("/contatti")
  const ts = Date.now()
  const name = `Carla Finta ${ts}`
  const email = `carla@crm-${ts}.it`
  await page.getByRole("button", { name: "Aggiungi contatto" }).click()
  await page.getByLabel("Nome").fill(name)
  await page.getByLabel("Email").fill(email)
  await page.getByRole("button", { name: "Salva" }).click()
  await page.getByPlaceholder("Cerca nome, azienda, email…").fill(email)
  await page.getByRole("button", { name }).click()
  const sheet = page.getByRole("dialog")
  const region = sheet.getByRole("region", { name: "Relazione" })
  await expect(
    region.getByText("Ultimo contatto: nessuno registrato"),
  ).toBeVisible()
  const tie = region.getByLabel("Forza del legame")
  await expect(tie).toHaveValue("")
  await tie.selectOption({ label: "Legame stretto" })
  await expect(tie).toHaveValue("3")
  const weeks = region.getByLabel("Risentirsi ogni (settimane)")
  await weeks.fill("0")
  await expect(
    region.getByRole("button", { name: "Salva frequenza" }),
  ).toBeDisabled()
  await weeks.fill("4")
  const saved = page.waitForResponse(
    (r) =>
      r.url().includes("/api/v1/contacts/") && r.request().method() === "PATCH",
  )
  await region.getByRole("button", { name: "Salva frequenza" }).click()
  expect((await saved).status()).toBe(200)
  await page.reload()
  const again = page
    .getByRole("dialog")
    .getByRole("region", { name: "Relazione" })
  await again.waitFor() // dopo il reload la scheda si riapre dall'indirizzo (?c=): sul runner Windows può tardare
  await expect(again.getByLabel("Forza del legame")).toHaveValue("3")
  await expect(again.getByLabel("Risentirsi ogni (settimane)")).toHaveValue("4")
  await again
    .getByLabel("Forza del legame")
    .selectOption({ label: "Non indicata" })
  await expect(again.getByLabel("Forza del legame")).toHaveValue("")
})
