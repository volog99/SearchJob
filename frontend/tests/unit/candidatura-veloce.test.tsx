// Collaudo C0d (precisazione del capo del 05/12/2026): «Candidatura veloce» apre subito la finestra nella stessa
// pagina, anche mentre CV e lettera si preparano; la finestra mostra la candidatura completa e chiede «Confermi
// l'invio?». «Conferma» invia, «Annulla» ed Esc non inviano nulla. Servizi finti: nessuna richiesta vera.
import {
  afterAll,
  afterEach,
  beforeAll,
  describe,
  expect,
  test,
} from "bun:test"
import { act } from "react"

import {
  type ApplicationOut,
  ApplicationsService,
  type JobWithMatch,
} from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let JobDetail: typeof import("../../src/components/Jobs/JobDetail").default
let TopJobs: typeof import("../../src/components/Dashboard/TopJobs").default

beforeAll(async () => {
  registerDom()
  JobDetail = (await import("../../src/components/Jobs/JobDetail")).default
  TopJobs = (await import("../../src/components/Dashboard/TopJobs")).default
})
afterAll(unregisterDom)

const original = {
  apply: ApplicationsService.apply,
  send: ApplicationsService.send,
}
afterEach(() => {
  Object.assign(ApplicationsService, original)
  document.body.innerHTML = ""
})

const JOB_ID = "33333333-3333-3333-3333-333333333333"
const ITEM = {
  job: {
    id: JOB_ID,
    profile_id: "p",
    source: "manuale",
    url: null,
    status: "pronto",
    data: { title: "Carrellista finto", company: "Logistica Finta" },
  },
  match: { job_id: JOB_ID, profile_id: "p", score: 80, scam_flags: [] },
} as unknown as JobWithMatch

const BASE = {
  job_id: JOB_ID,
  title: "Carrellista finto",
  company: "Logistica Finta",
  recipient: "hr@logistica-finta.example",
  sent_at: null,
  attachments: [],
  kind: "job",
}
const EMAIL: ApplicationOut = {
  ...BASE,
  id: "44444444-4444-4444-4444-444444444444",
  channel: "email",
  status: "anteprima",
  reason: null,
  preview: {
    id: "55555555-5555-5555-5555-555555555555",
    channel: "email",
    recipient: "hr@logistica-finta.example",
    subject: "Candidatura: Carrellista finto — Marco Finto",
    body: "Gentili responsabili,\n\nsono un carrellista finto.",
    attachments: ["CV_Marco_Finto.pdf", "Carta_Finta.jpg"],
    files: [
      {
        name: "CV_Marco_Finto.pdf",
        kind: "cv",
        mime: "application/pdf",
        document_id: "66666666-6666-6666-6666-666666666666",
      },
      {
        name: "Carta_Finta.jpg",
        kind: "identita",
        mime: "image/jpeg",
        document_id: "77777777-7777-7777-7777-777777777777",
      },
    ],
    fields: [],
  },
}
const FORM: ApplicationOut = {
  ...EMAIL,
  channel: "form",
  preview: {
    id: "55555555-5555-5555-5555-555555555555",
    channel: "form",
    recipient: "https://lavora.logistica-finta.example/candidati",
    subject: null,
    body: "Gentili responsabili, lettera finta.",
    attachments: ["CV.pdf", "Lettera.pdf"],
    files: [
      {
        name: "CV.pdf",
        kind: "cv",
        mime: "application/pdf",
        document_id: null,
      },
      {
        name: "Lettera.pdf",
        kind: "lettera",
        mime: "application/pdf",
        document_id: null,
      },
    ],
    fields: [
      { label: "Nome", value: "Marco" },
      { label: "Email", value: "marco.finto@example.com" },
    ],
  },
}

const asData = <T,>(data: T) => Promise.resolve({ data }) as never
const dialog = () =>
  document.body.querySelector<HTMLElement>("[data-testid='anteprima-invio']")
const button = (root: ParentNode, name: string) =>
  [...root.querySelectorAll<HTMLButtonElement>("button")].find(
    (b) => b.textContent?.trim() === name,
  )

/** `apply` finto che risponde solo quando il test lo decide: la finestra deve aprirsi prima. */
function heldApply() {
  let release: (out: ApplicationOut) => void = () => {}
  let calls = 0
  ApplicationsService.apply = (() => {
    calls += 1
    return new Promise((resolve) => {
      release = (out) => resolve({ data: out } as never)
    })
  }) as never
  return { release: (out: ApplicationOut) => release(out), calls: () => calls }
}

function sendSpy(out: Partial<ApplicationOut> = { status: "inviata" }) {
  const sent: unknown[] = []
  ApplicationsService.send = ((opts: { body: unknown }) => {
    sent.push(opts.body)
    return asData({ ...EMAIL, preview: null, ...out })
  }) as never
  return sent
}

async function openFromDetail() {
  const view = await mountInRouter(
    <JobDetail item={ITEM} profileId="p" threshold={60} />,
  )
  const quick = button(view.container, "Candidatura veloce")
  expect(quick).toBeDefined()
  act(() => quick?.click())
  await flush()
  return view
}

describe("Candidatura veloce: la finestra si apre subito", () => {
  test("dal dettaglio dell'annuncio: attesa visibile, poi l'anteprima; nessun invio", async () => {
    const apply = heldApply()
    const sent = sendSpy()
    const view = await openFromDetail()
    expect(dialog()?.textContent).toContain("Preparo CV e lettera")
    expect(button(dialog() as HTMLElement, "Conferma")?.disabled).toBe(true)
    apply.release(EMAIL)
    await flush()
    expect(dialog()?.textContent).toContain("Confermi l'invio?")
    expect(dialog()?.textContent).toContain("hr@logistica-finta.example")
    expect(apply.calls()).toBe(1)
    expect(sent).toEqual([])
    view.unmount()
  })

  test("da «Migliori annunci nuovi» del Pannello: stessa finestra, senza passare dagli Annunci", async () => {
    const apply = heldApply()
    const view = await mountInRouter(
      <TopJobs
        profileId="p"
        jobs={[
          {
            job_id: JOB_ID,
            title: "Carrellista finto",
            company: "Logistica Finta",
            score: 80,
          },
        ]}
      />,
    )
    const quick = button(view.container, "Candidatura veloce")
    expect(quick).toBeDefined()
    act(() => quick?.click())
    await flush()
    expect(dialog()?.textContent).toContain("Preparo CV e lettera")
    apply.release(EMAIL)
    await flush()
    expect(dialog()?.textContent).toContain("Confermi l'invio?")
    view.unmount()
  })

  test("se la preparazione si ferma, il motivo resta nella finestra", async () => {
    const apply = heldApply()
    const view = await openFromDetail()
    apply.release({
      ...EMAIL,
      status: "serve_intervento",
      reason: "Configura l'account email in Impostazioni",
      preview: null,
    })
    await flush()
    expect(dialog()?.textContent).toContain(
      "Serve il tuo intervento: Configura l'account email in Impostazioni",
    )
    expect(button(dialog() as HTMLElement, "Conferma")).toBeUndefined()
    view.unmount()
  })
})

describe("La finestra mostra la candidatura completa e chiede conferma", () => {
  test("email: destinatario, oggetto, testo e ogni allegato con ruolo e tipo", async () => {
    ApplicationsService.apply = (() => asData(EMAIL)) as never
    const view = await openFromDetail()
    const text = dialog()?.textContent ?? ""
    for (const part of [
      "Confermi l'invio?",
      "hr@logistica-finta.example",
      "Candidatura: Carrellista finto — Marco Finto",
      "sono un carrellista finto.",
      "CV_Marco_Finto.pdf",
      "CV · PDF",
      "Carta_Finta.jpg",
      "Documento d'identità · JPG",
    ])
      expect(text).toContain(part)
    expect(button(dialog() as HTMLElement, "Annulla")).toBeDefined()
    expect(
      dialog()?.querySelector(
        "button[aria-label='Scarica CV_Marco_Finto.pdf']",
      ),
    ).not.toBeNull()
    view.unmount()
  })

  test("modulo web: pagina, lettera, file caricati e dati compilati", async () => {
    ApplicationsService.apply = (() => asData(FORM)) as never
    const view = await openFromDetail()
    const text = dialog()?.textContent ?? ""
    for (const part of [
      "https://lavora.logistica-finta.example/candidati",
      "lettera finta.",
      "Lettera.pdf",
      "Lettera di presentazione · PDF",
      "Nome",
      "marco.finto@example.com",
    ])
      expect(text).toContain(part)
    view.unmount()
  })

  test("«Conferma» invia proprio l'anteprima mostrata", async () => {
    ApplicationsService.apply = (() => asData(EMAIL)) as never
    const sent = sendSpy()
    const view = await openFromDetail()
    act(() => button(dialog() as HTMLElement, "Conferma")?.click())
    await flush()
    expect(sent).toEqual([{ preview_id: EMAIL.preview?.id }])
    expect(dialog()).toBeNull()
    view.unmount()
  })

  test("un invio non riuscito mostra il motivo nella finestra", async () => {
    ApplicationsService.apply = (() => asData(EMAIL)) as never
    sendSpy({
      status: "serve_intervento",
      reason: "Annuncio non più disponibile",
    })
    const view = await openFromDetail()
    act(() => button(dialog() as HTMLElement, "Conferma")?.click())
    await flush()
    expect(dialog()?.textContent).toContain(
      "Serve il tuo intervento: Annuncio non più disponibile",
    )
    view.unmount()
  })

  test("durante l'invio Annulla ed Esc non chiudono: l'esito resta nella finestra", async () => {
    ApplicationsService.apply = (() => asData(EMAIL)) as never
    let release: (out: ApplicationOut) => void = () => {}
    ApplicationsService.send = (() =>
      new Promise((resolve) => {
        release = (out) => resolve({ data: out } as never)
      })) as never
    const view = await openFromDetail()
    act(() => button(dialog() as HTMLElement, "Conferma")?.click())
    await flush()
    expect(button(dialog() as HTMLElement, "Annulla")?.disabled).toBe(true)
    act(() => {
      document.dispatchEvent(
        new KeyboardEvent("keydown", { key: "Escape", bubbles: true }),
      )
    })
    await flush()
    expect(dialog()?.textContent).toContain("Invio…")
    release({
      ...EMAIL,
      status: "serve_intervento",
      reason: "Server di posta non raggiungibile",
      preview: null,
    })
    await flush()
    expect(dialog()?.textContent).toContain(
      "Serve il tuo intervento: Server di posta non raggiungibile",
    )
    expect(dialog()?.querySelector("h2")?.textContent).toBe("Candidatura ferma")
    view.unmount()
  })

  test("il titolo segue lo stato: una candidatura già inviata non è «non inviata»", async () => {
    ApplicationsService.apply = (() =>
      asData({
        ...EMAIL,
        status: "inviata",
        sent_at: "2026-12-05T10:00:00Z",
        preview: null,
      })) as never
    const view = await openFromDetail()
    expect(dialog()?.querySelector("h2")?.textContent).toBe(
      "Candidatura inviata",
    )
    view.unmount()
  })

  test("«Annulla» ed Esc chiudono senza inviare", async () => {
    ApplicationsService.apply = (() => asData(EMAIL)) as never
    const sent = sendSpy()
    const view = await openFromDetail()
    act(() => button(dialog() as HTMLElement, "Annulla")?.click())
    await flush()
    expect(dialog()).toBeNull()
    act(() => button(view.container, "Candidatura veloce")?.click())
    await flush()
    expect(dialog()).not.toBeNull()
    act(() => {
      document.dispatchEvent(
        new KeyboardEvent("keydown", { key: "Escape", bubbles: true }),
      )
    })
    await flush()
    expect(dialog()).toBeNull()
    expect(sent).toEqual([])
    view.unmount()
  })
})
