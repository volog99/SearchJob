// I10, interfaccia dell'invio automatico (spec §8): impostazioni di «Da solo» (backend vero), aziende preferite,
// filtro «Inviate da solo», dettaglio dell'invio, esito incerto e «Moduli imparati» (API simulate: nulla parte).
// Con SHOTS=<cartella> salva anche le schermate per la revisione.
import { expect, type Page, test } from "@playwright/test"

test.use({ viewport: { width: 1366, height: 900 } })
// il ritmo per sito è un'impostazione unica di tutta l'app: mai due prove insieme su di essa
test.describe.configure({ mode: "serial" })

async function shot(page: Page, name: string) {
  if (process.env.SHOTS)
    await page.screenshot({
      path: `${process.env.SHOTS}/${name}.png`,
      animations: "disabled",
    })
}

const BASE = {
  job_id: "00000000-0000-4000-8000-00000000000a",
  company: "Ditta Finta",
  location: "Bologna",
  recipient: null,
  channel: "form",
  reason: null,
  sent_at: "2026-11-03T08:00:00Z",
  attachments: ["CV_finto.pdf"],
  followup_draft: null,
  followup_sent_at: null,
  interview_at: null,
  interview_location: null,
  status_manual: false,
  kind: "job",
  self_reported: false,
  status: "inviata",
}

const APPS = [
  {
    ...BASE,
    id: "00000000-0000-4000-8000-000000000001",
    title: "Carrellista da solo",
    sent_by: "da_solo",
    outcome: "incerto",
  },
  {
    ...BASE,
    id: "00000000-0000-4000-8000-000000000002",
    title: "Magazziniere a mano",
    sent_by: "capo",
    outcome: "confermata",
  },
]

const EVENTS = [
  ["ricetta", "greenhouse ditta-finta, versione 2"],
  [
    "segnali",
    "pagina di conferma sì · richiesta di invio accettata no · email dell'azienda no",
  ],
  ["selezionatore", "voto 8/10 · Poco legata all'annuncio"],
].map(([kind, detail], i) => ({
  id: `00000000-0000-4000-8000-0000000000e${i}`,
  kind,
  detail,
  screenshot: false,
  created_at: "2026-11-03T08:00:00Z",
}))

test("«Inviate da solo» filtra l'elenco; il dettaglio dice canale, ricetta, segnali e voto", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({ json: APPS }),
  )
  await page.route("**/api/v1/applications/*/events", (route) =>
    route.fulfill({ json: EVENTS }),
  )
  await page.goto("/candidature")
  const tabs = page.getByRole("tablist", { name: "Quali candidature" })
  await tabs.getByRole("tab", { name: "Inviate da solo 1" }).click()
  const detail = page.getByTestId("dettaglio-candidatura")
  await expect(detail).toContainText("Carrellista da solo")
  await expect(page.getByText("Magazziniere a mano")).toHaveCount(0)
  await expect(detail).toContainText("modulo · da solo")
  await expect(detail).toContainText("greenhouse ditta-finta, versione 2")
  await expect(detail).toContainText("pagina di conferma sì")
  await expect(detail).toContainText("voto 8/10")
  await expect(detail.getByRole("button", { name: "È partita" })).toBeVisible()
  await shot(page, "candidature-da-solo")
})

test("le impostazioni di «Da solo» si salvano e restano", async ({ page }) => {
  await page.goto("/settings/candidature")
  const gap = page.getByLabel("Minuti tra due invii allo stesso sito")
  await gap.waitFor()
  await expect(gap).toHaveValue(/\d+/)
  // il numero si salva all'uscita dal campo
  const save = async (value: string) => {
    const saved = page.waitForResponse(
      (r) =>
        r.request().method() === "PUT" && r.url().endsWith("/settings/app"),
    )
    await gap.fill(value)
    await gap.blur()
    expect((await saved).ok()).toBe(true)
  }
  const next = (await gap.inputValue()) === "45" ? "50" : "45"
  await save(next)
  await page.reload()
  await gap.waitFor()
  await expect(gap).toHaveValue(next)
  const exporting = page.getByRole("switch", {
    name: "Esporta anche le candidature dopo ogni giro",
  })
  await expect(exporting).toBeVisible()
  await expect(
    page.getByLabel("Giorni tra due candidature alla stessa azienda"),
  ).toHaveValue("30")
  await gap.scrollIntoViewIfNeeded()
  await shot(page, "impostazioni-da-solo")
  await exporting.scrollIntoViewIfNeeded()
  await shot(page, "impostazioni-da-solo-in-fondo")
  await save("20")
})

test("aziende preferite: si aggiungono e si tolgono in Preferenze", async ({
  page,
}) => {
  const name = `Preferita Finta ${Date.now()}`
  await page.goto("/preferenze")
  await page.getByText("Altri filtri", { exact: true }).click()
  const input = page.getByLabel("Aziende preferite")
  await input.fill(name)
  await input.press("Enter")
  const remove = page.getByRole("button", {
    name: `Togli dai preferiti: ${name}`,
  })
  await expect(remove).toBeVisible()
  await remove.scrollIntoViewIfNeeded()
  await shot(page, "preferenze-aziende-preferite")
  await remove.click()
  await expect(remove).toHaveCount(0)
})

test("«Moduli imparati»: versione, stato e campi da confermare", async ({
  page,
}) => {
  await page.route("**/api/v1/form-recipes", (route) =>
    route.fulfill({
      json: [
        {
          id: "00000000-0000-4000-8000-0000000000f1",
          ats: "greenhouse",
          tenant: "ditta-finta",
          version: 2,
          status: "nuova",
          last_ok_at: "2026-11-03T08:00:00Z",
          pending: [{ name: "Recapito", canonical: "telefono" }],
        },
      ],
    }),
  )
  await page.goto("/annunci?scheda=fonti")
  const list = page.getByTestId("moduli-imparati")
  await list.waitFor()
  await expect(list).toContainText("greenhouse · ditta-finta")
  await expect(list).toContainText("versione 2")
  await expect(list).toContainText("«Recapito» si compila con telefono")
  await list.evaluate((el) => el.scrollIntoView({ block: "center" }))
  await shot(page, "fonti-moduli-imparati")
})
