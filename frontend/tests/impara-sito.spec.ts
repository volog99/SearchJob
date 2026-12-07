// «Impara un sito» (F56, R9d PR3): la finestra di apprendimento, le righe di Fonti e il numero nella barra laterale.
// Il backend è finto (`tests/utils/learn.ts`): qui si prova l'interfaccia, il lavoro vero lo prova il backend.
import { expect, type Page, test } from "@playwright/test"
import {
  fakeLearning,
  type Learn,
  learnState,
  RECIPE,
  withEvents,
} from "./utils/learn"

const PROPOSAL = {
  id: "s-learn",
  profile_id: "p",
  kind: "sito",
  name: "Ditta Finta",
  status: "proposta",
  last_error: null,
  last_run_at: null,
  created_at: "2026-12-01T00:00:00Z",
  config: {
    domain: "ditta-finta.it",
    url: "https://ditta-finta.it/lavora",
    classe: "layout",
  },
}
const LEARNED = {
  ...PROPOSAL,
  kind: "recipe_page",
  status: "attiva",
  config: { url: "https://ditta-finta.it/lavora" },
}
const OTHER_SITE =
  "https://accesso-altrove.example/area/riservata/entra?lingua=it&ritorno=%2Flavora"

async function openFonti(page: Page, source: object) {
  for (const path of ["applications", "jobs"])
    await page.route(`**/api/v1/profiles/*/${path}`, (r) =>
      r.fulfill({ json: [] }),
    )
  await page.route("**/api/v1/profiles/*/search/last", (r) =>
    r.fulfill({ json: null }),
  )
  await page.route("**/api/v1/profiles/*/sources", (r) =>
    r.fulfill({ json: [source] }),
  )
  await page.goto("/annunci")
  await page.getByRole("tab", { name: /Fonti/ }).click()
}

const dialog = (page: Page) =>
  page.getByRole("dialog", { name: /Apprendimento sito/ })

test("da proposta: «Impara» apre la finestra, parte, mostra l'anteprima e attiva la fonte", async ({
  page,
}) => {
  const box: { state: Learn | null } = { state: null }
  const calls = await fakeLearning(page, box, (sub) => {
    if (sub === "confirm")
      return learnState({
        status: "finita",
        step: "ricetta",
        window_open: false,
        recipe: RECIPE,
      })
    return withEvents(
      ["Avvio: imparo come leggere questo sito", "Ricetta pronta"],
      {
        status: "anteprima",
        step: "ricetta",
        needs_attention: true,
        window_open: false,
        recipe: RECIPE,
        reason: "Ricetta pronta: controlla l'anteprima e conferma",
        preview: [
          {
            title: "Magazziniere notturno",
            location: "Brescia",
            date: "2026-12-03",
          },
          { title: "Carrellista", date: "2026-12-05" },
        ],
      },
    )
  })
  await openFonti(page, PROPOSAL)
  await page.getByRole("button", { name: "Impara Ditta Finta" }).click()
  const d = dialog(page)
  await expect(d).toContainText("https://ditta-finta.it/lavora")
  await expect(d).toContainText("una volta sola")
  await d.getByRole("button", { name: "Impara questo sito" }).click()
  await expect(d.getByTestId("stato-apprendimento")).toHaveText(
    "Ricetta pronta: controlla",
  )
  expect(calls.find((c) => c.method === "POST" && c.sub === "")?.body).toEqual({
    login_url: null,
    confirmed: true,
  })
  const rows = d.getByTestId("anteprima-apprendimento").locator("tbody tr")
  await expect(rows).toHaveCount(2)
  await expect(rows.first()).toContainText("Carrellista") // dal più recente
  await expect(rows.first()).toContainText("da verificare") // senza luogo
  await expect(d).toContainText("Cambi la frequenza dalla riga della fonte")
  await d.getByRole("button", { name: "Usa questo sito" }).click()
  await expect(d.getByTestId("fonte-attivata")).toContainText("Fonte attivata")
  expect(calls.find((c) => c.sub === "confirm")?.body).toEqual({ accept: true })
})

test("accesso: spiega la finestra del browser e risponde «Ho fatto l'accesso»; nessun pulsante finto", async ({
  page,
}) => {
  const box: { state: Learn | null } = {
    state: withEvents(["Apro la finestra per l'accesso"], {
      status: "accesso",
      step: "accesso",
      needs_attention: true,
      question:
        "Accedi al sito nella finestra che si è aperta (se compare un CAPTCHA risolvilo tu). Poi continuo da solo.",
    }),
  }
  const calls = await fakeLearning(page, box, () =>
    withEvents(["Accesso riconosciuto e salvato nella cassaforte"], {
      status: "lettura",
    }),
  )
  await openFonti(page, PROPOSAL)
  await page
    .getByRole("button", { name: "Rispondi e riprendi Ditta Finta" })
    .click()
  const d = dialog(page)
  await expect(d.getByTestId("stato-apprendimento")).toHaveText(
    "In attesa di te",
  )
  await expect(d).toContainText("Si è aperta una finestra del browser")
  await expect(d).toContainText("non va mai all'AI")
  for (const nome of [
    /Correggi a mano/,
    /Salva le credenziali/,
    /Avanzate/,
    /Apri la pagina di accesso/,
  ])
    await expect(d.getByRole("button", { name: nome })).toHaveCount(0)
  await expect(d.getByRole("switch")).toHaveCount(0)
  await d.getByRole("button", { name: "Ho fatto l'accesso" }).click()
  await expect(d.getByTestId("stato-apprendimento")).toHaveText(
    "Sto leggendo il sito",
  )
  expect(calls.find((c) => c.sub === "answer")?.body).toEqual({
    answer: "fatto",
  })
})

test("CAPTCHA: lo risolve l'utente nella finestra; nessun pulsante lo risolve", async ({
  page,
}) => {
  const box: { state: Learn | null } = {
    state: withEvents(["Compare un CAPTCHA: lo risolvi tu nella finestra"], {
      status: "accesso",
      step: "accesso",
      needs_attention: true,
      captchas: 1,
      question:
        "Risolvi il CAPTCHA nella finestra del browser, poi continuo da solo.",
    }),
  }
  await fakeLearning(page, box)
  await openFonti(page, PROPOSAL)
  await page
    .getByRole("button", { name: "Rispondi e riprendi Ditta Finta" })
    .click()
  const d = dialog(page)
  await expect(d).toContainText("Risolvilo tu nella finestra: io non lo faccio")
  await expect(d).toContainText("CAPTCHA incontrati: 1")
  await expect(d.getByRole("button", { name: /^Risolvi/i })).toHaveCount(0)
  await expect(
    d.getByRole("button", { name: "L'ho risolto, riprendi" }),
  ).toBeVisible()
})

test("accesso su un altro sito: l'indirizzo si legge intero e «No» annulla", async ({
  page,
}) => {
  const box: { state: Learn | null } = {
    state: withEvents(
      ["La pagina di accesso è su un altro sito: chiedo conferma"],
      {
        status: "in_pausa",
        step: "accesso",
        needs_attention: true,
        window_open: false,
        can_resume: true,
        question: `La pagina di accesso non è sul sito della fonte. Apro questo indirizzo? ${OTHER_SITE}`,
      },
    ),
  }
  const calls = await fakeLearning(page, box, () =>
    learnState({ status: "annullata", window_open: false }),
  )
  await openFonti(page, PROPOSAL)
  await page
    .getByRole("button", { name: "Rispondi e riprendi Ditta Finta" })
    .click()
  const d = dialog(page)
  await expect(d.getByTestId("indirizzo-completo")).toHaveText(OTHER_SITE)
  await expect(d).toContainText("Il sito è diverso da quello della fonte")
  await expect(
    d.getByRole("button", { name: "Sì, apri questo indirizzo" }),
  ).toBeVisible()
  await d.getByRole("button", { name: "No, annulla" }).click()
  await expect(d.getByTestId("stato-apprendimento")).toHaveText("Annullato")
  expect(calls.find((c) => c.sub === "answer")?.body).toEqual({ answer: "no" })
})

test("Pausa e Avanti un passo: due rotte vere, e «Riprendi» da dove si era", async ({
  page,
}) => {
  const box: { state: Learn | null } = { state: withEvents(["Leggo il sito"]) }
  const calls = await fakeLearning(page, box, (sub) =>
    sub === "pause"
      ? withEvents(["Leggo il sito", "In pausa"], {
          status: "in_pausa",
          window_open: false,
          can_resume: true,
        })
      : sub === "step"
        ? withEvents(["Leggo il sito", "In pausa", "Avanti di un passo"], {
            status: "avvio",
            step: "lettura",
          })
        : learnState(),
  )
  await openFonti(page, PROPOSAL)
  await page.getByRole("button", { name: "Apri Ditta Finta" }).click()
  const d = dialog(page)
  await expect(d.getByTestId("stato-apprendimento")).toHaveText(
    "Sto leggendo il sito",
  )
  await d.getByRole("button", { name: "Pausa", exact: true }).click()
  await expect(d.getByTestId("stato-apprendimento")).toHaveText("In pausa")
  await expect(d.getByRole("button", { name: "Riprendi" })).toBeVisible()
  await d.getByRole("button", { name: "Avanti un passo" }).click()
  await expect(d.getByTestId("stato-apprendimento")).toHaveText("Sto partendo")
  expect(calls.filter((c) => c.method === "POST").map((c) => c.sub)).toEqual([
    "pause",
    "step",
  ])
  await expect(
    d.getByRole("listitem").filter({ hasText: "Avanti di un passo" }),
  ).toHaveCount(1)
})

test("finestra del browser chiusa: avviso fermo con «Riprendi» e «Annulla»", async ({
  page,
}) => {
  const box: { state: Learn | null } = {
    state: withEvents(["Apro la finestra per l'accesso"], {
      status: "accesso",
      step: "accesso",
      window_open: false,
    }),
  }
  const calls = await fakeLearning(page, box, () =>
    withEvents(["Apro la finestra per l'accesso"], { status: "accesso" }),
  )
  await openFonti(page, PROPOSAL)
  await page.getByRole("button", { name: "Apri Ditta Finta" }).click()
  const d = dialog(page)
  await expect(d.getByTestId("finestra-chiusa")).toContainText(
    "La finestra del browser è stata chiusa. Il lavoro è fermo.",
  )
  await d
    .getByTestId("finestra-chiusa")
    .getByRole("button", { name: "Riprendi" })
    .click()
  await expect(d.getByTestId("finestra-chiusa")).toHaveCount(0)
  expect(calls.find((c) => c.method === "POST")?.sub).toBe("")
})

test("«Annulla» chiede conferma sul posto e ferma l'apprendimento", async ({
  page,
}) => {
  const box: { state: Learn | null } = { state: withEvents(["Leggo il sito"]) }
  const calls = await fakeLearning(page, box, () =>
    learnState({ status: "annullata", window_open: false }),
  )
  await openFonti(page, PROPOSAL)
  await page.getByRole("button", { name: "Apri Ditta Finta" }).click()
  const d = dialog(page)
  await d.getByRole("button", { name: "Annulla", exact: true }).click()
  await expect(d).toContainText(
    "Fermo l'apprendimento? Le pagine già lette restano nel diario.",
  )
  expect(calls.filter((c) => c.sub === "answer")).toHaveLength(0)
  await d.getByRole("button", { name: "Sì, fermo" }).click()
  await expect(d.getByTestId("stato-apprendimento")).toHaveText("Annullato")
  await expect(d.getByRole("button", { name: "Riprova da capo" })).toBeVisible()
})

test("chiudere la finestra con Esc non ferma nulla: la riga dice ancora «Sto imparando»", async ({
  page,
}) => {
  const box: { state: Learn | null } = { state: withEvents(["Leggo il sito"]) }
  const calls = await fakeLearning(page, box)
  await openFonti(page, PROPOSAL)
  await page.getByRole("button", { name: "Apri Ditta Finta" }).click()
  await expect(dialog(page)).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(dialog(page)).toHaveCount(0)
  await expect(page.getByTestId("stato-riga-apprendimento")).toHaveText(
    "Sto imparando",
  )
  expect(calls.filter((c) => c.method === "POST")).toHaveLength(0)
})

test("Correggi a mano: solo selettori, mai l'indirizzo di partenza; accesso su altro sito chiede conferma", async ({
  page,
}) => {
  const preview = [
    { title: "Posto 1", location: "Brescia", date: "2026-12-05" },
  ]
  const box: { state: Learn | null } = {
    state: withEvents(["Ricetta pronta"], {
      status: "anteprima",
      step: "ricetta",
      needs_attention: true,
      window_open: false,
      preview,
      recipe: {
        ...RECIPE,
        login: { url: "https://ditta-finta.it/accedi", logged_in: "a.esci" },
      },
    }),
  }
  const calls = await fakeLearning(page, box, (_sub, body) => {
    const b = body as {
      login_url?: string
      confirm_login?: boolean
      confirm_login_url?: string
    }
    if (
      b.login_url &&
      !(b.confirm_login && b.confirm_login_url === b.login_url)
    )
      return {
        error: 409,
        detail: `La pagina di accesso non è sul sito della fonte. Apro questo indirizzo? ${b.login_url}`,
      }
    return withEvents(["Ricetta pronta", "Anteprima rifatta"], {
      status: "anteprima",
      step: "ricetta",
      needs_attention: true,
      window_open: false,
      preview,
      recipe: {
        ...RECIPE,
        list_item: "div.card",
        login: { url: "https://ditta-finta.it/accedi", logged_in: "a.esci" },
      },
    })
  })
  await openFonti(page, PROPOSAL)
  await page.getByRole("button", { name: "Apri Ditta Finta" }).click()
  const d = dialog(page)
  await d.getByRole("button", { name: "Correggi a mano" }).click()
  const form = d.getByRole("form", { name: "Correggi a mano" })
  await expect(form.getByLabel("Dove sta ogni annuncio")).toHaveValue("li.job")
  await expect(form.getByLabel(/start|partenza/i)).toHaveCount(0)
  await form.getByLabel("Dove sta ogni annuncio").fill("div.card")
  await form.getByRole("button", { name: "Applica la correzione" }).click()
  await expect(d.getByRole("form", { name: "Correggi a mano" })).toHaveCount(0)
  expect(calls.find((c) => c.sub === "correct")?.body).toEqual({
    list_item: "div.card",
  })
  // accesso su un altro sito: prima l'indirizzo intero, poi la conferma
  await d.getByRole("button", { name: "Correggi a mano" }).click()
  await d.getByLabel("Pagina di accesso").fill(OTHER_SITE)
  await d.getByRole("button", { name: "Applica la correzione" }).click()
  await expect(
    d.getByRole("alert").filter({ hasText: OTHER_SITE }),
  ).toBeVisible()
  await d.getByRole("button", { name: "Sì, usa questo indirizzo" }).click()
  const sent = calls.filter((c) => c.sub === "correct").at(-1)?.body as {
    confirm_login: boolean
    confirm_login_url: string
    login_url: string
  }
  expect(sent.confirm_login).toBe(true)
  expect(sent.confirm_login_url).toBe(OTHER_SITE) // proprio l'indirizzo mostrato
  expect(sent.login_url).toBe(OTHER_SITE)
})

test("fonte imparata: sessione, CAPTCHA, «Dimentica la sessione» con conferma sul posto e senza «Annulla»", async ({
  page,
}) => {
  const box: { state: Learn | null } = {
    state: withEvents(["Fonte attivata"], {
      status: "finita",
      step: "ricetta",
      window_open: false,
      session_saved: true,
      session_expires: "2027-01-05T10:00:00Z",
      captchas: 2,
      captchas_30d: 3,
      recipe: {
        ...RECIPE,
        login: { url: "https://ditta-finta.it/accedi", logged_in: "a.esci" },
      },
    }),
  }
  await fakeLearning(page, box)
  let deleted = 0
  await page.route("**/api/v1/sources/s-learn/session", (r) => {
    deleted++
    box.state = { ...box.state, session_saved: false, session_expires: null }
    return r.fulfill({ json: { message: "Credenziali dimenticate" } })
  })
  await openFonti(page, LEARNED)
  const info = page.getByTestId("riga-apprendimento")
  await expect(info).toContainText(
    "Accesso: sessione salvata, valida fino al 5 gen",
  )
  await expect(info).toContainText("CAPTCHA nell'ultimo apprendimento: 2")
  await expect(info).toContainText("negli ultimi 30 giorni: 3")
  await info.getByRole("button", { name: /Dimentica la sessione/ }).click()
  const ask = page.getByTestId("conferma-dimentica")
  await expect(ask).toContainText(
    "Si cancella dalla cassaforte l'accesso salvato",
  )
  await expect(ask).toContainText("Non si può annullare")
  expect(deleted).toBe(0) // finché non si conferma, nulla si cancella
  await ask.getByRole("button", { name: "Sì, dimentica" }).click()
  await expect(info).toContainText("Accesso da rifare")
  expect(deleted).toBe(1)
  await expect(page.getByRole("button", { name: "Annulla" })).toHaveCount(0)
})

test("fonte imparata: «Rivedi le istruzioni» apre il diario in sola lettura", async ({
  page,
}) => {
  const box: { state: Learn | null } = {
    state: withEvents(["Avvio", "Accesso già salvato", "Fonte attivata"], {
      status: "finita",
      step: "ricetta",
      window_open: false,
      recipe: RECIPE,
    }),
  }
  await fakeLearning(page, box)
  await openFonti(page, LEARNED)
  await page.getByRole("button", { name: "Rivedi le istruzioni" }).click()
  const d = dialog(page)
  await expect(d.getByTestId("stato-apprendimento")).toHaveText(
    "Istruzioni pronte",
  )
  await expect(
    d.getByTestId("diario-apprendimento").getByRole("listitem"),
  ).toHaveCount(3)
  await expect(
    d.getByRole("region", { name: "Istruzioni di lettura" }),
  ).toContainText("Titolo")
  await expect(d.getByRole("button", { name: "Pausa" })).toHaveCount(0)
})

test("barra laterale: il numero delle domande compare con una domanda e sparisce senza", async ({
  page,
}) => {
  const box: { state: Learn | null } = {
    state: withEvents(["Apro la finestra"], {
      status: "accesso",
      needs_attention: true,
      question: "Accedi al sito nella finestra che si è aperta",
    }),
  }
  await fakeLearning(page, box)
  await openFonti(page, PROPOSAL)
  await expect(page.getByTestId("domande-fonti")).toContainText("1")
  await expect(page.getByTestId("domande-fonti")).toHaveAttribute(
    "title",
    "Una domanda per te in Fonti",
  )
  box.state = null
  await page.reload()
  await page.getByRole("tab", { name: /Fonti/ }).waitFor()
  await expect(page.getByTestId("domande-fonti")).toHaveCount(0)
})

test("«Rivedi da capo» non spende senza un nuovo clic che mostra il costo", async ({
  page,
}) => {
  const box: { state: Learn | null } = {
    state: withEvents(["Ricetta pronta"], {
      status: "anteprima",
      step: "ricetta",
      needs_attention: true,
      window_open: false,
      preview: [
        {
          title: "Posto 1",
          company: "Ditta Finta",
          location: "Brescia",
          date: "2026-12-05",
        },
      ],
      recipe: RECIPE,
    }),
  }
  await page.route("**/api/v1/ai/estimate*", (r) =>
    r.fulfill({
      json: {
        eur: 0.02,
        local: false,
        available: true,
        text: "circa 2 centesimi",
      },
    }),
  )
  const calls = await fakeLearning(page, box, () =>
    withEvents(["Rileggo il sito da capo"], { status: "avvio" }),
  )
  await openFonti(page, PROPOSAL)
  await page.getByRole("button", { name: "Apri Ditta Finta" }).click()
  const d = dialog(page)
  await expect(
    d
      .getByTestId("anteprima-apprendimento")
      .getByRole("columnheader", { name: "Azienda" }),
  ).toBeVisible()
  await d.getByRole("button", { name: "Rivedi da capo" }).click()
  const ask = d.getByTestId("conferma-rivedi")
  await expect(ask).toContainText("circa 2 centesimi")
  expect(calls.filter((c) => c.sub === "review")).toHaveLength(0) // il primo clic non spende
  await ask.getByRole("button", { name: "No", exact: true }).click()
  expect(calls.filter((c) => c.sub === "review")).toHaveLength(0)
  await d.getByRole("button", { name: "Rivedi da capo" }).click()
  await d.getByRole("button", { name: "Sì, rileggo" }).click()
  await expect
    .poll(() => calls.find((c) => c.sub === "review")?.body)
    .toEqual({ confirmed: true })
})

test("la domanda sulla cassaforte non ha pulsanti finti", async ({ page }) => {
  const box: { state: Learn | null } = {
    state: withEvents(["Serve la cassaforte"], {
      status: "in_pausa",
      step: "accesso",
      question: "La cassaforte è chiusa: sbloccala per salvare l'accesso.",
      needs_attention: true,
    }),
  }
  await fakeLearning(page, box)
  await openFonti(page, PROPOSAL)
  await page.getByRole("button", { name: /Rispondi e riprendi/ }).click()
  const q = dialog(page).getByTestId("domanda-apprendimento")
  await expect(q).toContainText("schermo di blocco")
  await expect(
    dialog(page).getByRole("button", { name: "Sblocca la cassaforte" }),
  ).toHaveCount(0)
})

test("dopo «Dimentica» la finestra si aggiorna, e «Rifai accesso» c'è anche lì", async ({
  page,
}) => {
  const box: { state: Learn | null } = {
    state: withEvents(["Fonte attivata"], {
      status: "finita",
      step: "ricetta",
      window_open: false,
      session_saved: true,
      recipe: {
        ...RECIPE,
        login: { url: "https://ditta-finta.it/accedi", logged_in: "a.esci" },
      },
    }),
  }
  await fakeLearning(page, box)
  await page.route("**/api/v1/sources/s-learn/session", (r) => {
    box.state = { ...box.state, session_saved: false }
    return r.fulfill({ json: { message: "Credenziali dimenticate" } })
  })
  await openFonti(page, LEARNED)
  await page.getByRole("button", { name: "Rivedi le istruzioni" }).click()
  const d = dialog(page)
  await expect(d.getByRole("button", { name: "Rifai accesso" })).toBeVisible()
  await d.getByRole("button", { name: /Dimentica la sessione/ }).click()
  await d.getByRole("button", { name: "Sì, dimentica" }).click()
  await expect(
    d.getByRole("button", { name: /Dimentica la sessione/ }),
  ).toHaveCount(0)
  await expect(d).toContainText("Accesso da rifare")
})

test("fonte con errore o annullata: la riga offre «Riprova»", async ({
  page,
}) => {
  const box: { state: Learn | null } = {
    state: withEvents(["Non riesco a leggere"], {
      status: "errore",
      window_open: false,
      reason: "Non riesco a leggere questo sito",
    }),
  }
  await fakeLearning(page, box)
  await openFonti(page, PROPOSAL)
  await expect(
    page
      .getByTestId("riga-apprendimento")
      .getByRole("button", { name: "Riprova" }),
  ).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Rivedi le istruzioni" }),
  ).toHaveCount(0)
})
