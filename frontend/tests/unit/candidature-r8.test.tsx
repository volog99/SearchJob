// R8: «Aggiungi» con quattro schede, titolo e lettera modificabili prima di «Conferma», «Elimina bozza» e
// «Inviata (segnata da te)». Servizi finti: nessuna richiesta vera, nessun invio. Solo dati finti.
import {
  afterAll,
  afterEach,
  beforeAll,
  describe,
  expect,
  test,
} from "bun:test"
import { act } from "react"

import { type ApplicationOut, ApplicationsService } from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let AddJobDialog: typeof import("../../src/components/Jobs/AddJobDialog").default
let SendPreviewDialog: typeof import("../../src/components/Applications/SendPreviewDialog").default
let ApplicationDetail: typeof import("../../src/components/Applications/ApplicationDetail").default
let StatusBadge: typeof import("../../src/components/Common/StatusBadge").default

beforeAll(async () => {
  registerDom()
  AddJobDialog = (await import("../../src/components/Jobs/AddJobDialog"))
    .default
  SendPreviewDialog = (
    await import("../../src/components/Applications/SendPreviewDialog")
  ).default
  ApplicationDetail = (
    await import("../../src/components/Applications/ApplicationDetail")
  ).default
  StatusBadge = (await import("../../src/components/Common/StatusBadge"))
    .default
})
afterAll(unregisterDom)

const original = {
  addOutside: ApplicationsService.addOutside,
  editPreview: ApplicationsService.editPreview,
  deleteDraft: ApplicationsService.deleteDraft,
  send: ApplicationsService.send,
  listEvents: ApplicationsService.listEvents,
}
afterEach(() => {
  Object.assign(ApplicationsService, original)
  document.body.innerHTML = ""
})

const asData = <T,>(data: T) => Promise.resolve({ data }) as never
const ID = "44444444-4444-4444-4444-444444444444"
const OLD = "55555555-5555-5555-5555-555555555555"
const NEW = "66666666-6666-6666-6666-666666666666"
const APP: ApplicationOut = {
  id: ID,
  job_id: "33333333-3333-3333-3333-333333333333",
  title: "Carrellista finto",
  company: "Logistica Finta",
  recipient: "hr@logistica-finta.example",
  channel: "email",
  status: "anteprima",
  reason: null,
  sent_at: null,
  attachments: [],
  kind: "job",
  self_reported: false,
  preview: {
    id: OLD,
    channel: "email",
    recipient: "hr@logistica-finta.example",
    subject: "Candidatura: Carrellista finto",
    body: "Gentili responsabili, lettera finta.",
    attachments: ["CV.pdf"],
    files: [
      {
        name: "CV.pdf",
        kind: "cv",
        mime: "application/pdf",
        document_id: null,
      },
    ],
    fields: [],
  },
}

const body = () => document.body
const button = (name: string) =>
  [...body().querySelectorAll<HTMLButtonElement>("button")].find(
    (b) => b.textContent?.trim() === name,
  )
const click = async (el: Element | undefined) => {
  expect(el).toBeDefined()
  act(() => (el as HTMLElement).click())
  await flush()
}
/** Scrive in un campo come l'utente: il valore passa dal setter nativo, poi l'evento `input`. */
async function type(el: Element | null, value: string) {
  expect(el).not.toBeNull()
  const proto =
    el instanceof HTMLTextAreaElement
      ? HTMLTextAreaElement.prototype
      : HTMLInputElement.prototype
  const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set
  // happy-dom non dichiara «oninput»: React ascolta allora fuoco e «keyup» (come dati-grezzi.test.tsx)
  act(() => (el as HTMLElement).focus())
  act(() => {
    setter?.call(el, value)
    el?.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true }))
  })
  await flush()
}
const field = (id: string) => body().querySelector(`#${id}`)

describe("Aggiungi: quattro schede", () => {
  test("link, testo, foto e candidatura fatta fuori; «Foto» ha il campo per scegliere l'immagine", async () => {
    const view = await mountInRouter(<AddJobDialog profileId="p" />)
    await click(button("Aggiungi"))
    const tabs = [...body().querySelectorAll("[role=tab]")].map((t) =>
      t.textContent?.trim(),
    )
    expect(tabs).toEqual(["Link", "Testo", "Foto", "Candidatura fatta fuori"])
    // Radix attiva la scheda con «mousedown», non con il clic
    act(() =>
      [...body().querySelectorAll<HTMLElement>("[role=tab]")]
        .find((t) => t.textContent === "Foto")
        ?.dispatchEvent(
          new MouseEvent("mousedown", { bubbles: true, button: 0 }),
        ),
    )
    await flush()
    expect(body().querySelector("input[type=file]")).not.toBeNull()
    expect(button("Scegli la foto")).toBeDefined()
    view.unmount()
  })

  test("candidatura fatta fuori: senza canale non si salva; con canale e data parte con quei dati", async () => {
    const calls: unknown[] = []
    ApplicationsService.addOutside = ((o: unknown) => {
      calls.push(o)
      return asData({ ...APP, status: "inviata", self_reported: true })
    }) as never
    const view = await mountInRouter(
      <AddJobDialog profileId="p" initialTab="fuori" />,
    )
    await click(button("Aggiungi"))
    const save = () => button("Salva la candidatura") as HTMLButtonElement
    expect(save().disabled).toBe(true) // profilo e campi vuoti: nessun errore, solo il pulsante spento
    await type(field("fuori-azienda"), "Trattoria Finta")
    expect(save().disabled).toBe(true) // manca il canale
    await click(
      [...body().querySelectorAll<HTMLElement>("[role=radio]")].find(
        (b) => b.textContent === "Passaparola",
      ),
    )
    await type(field("fuori-data"), "2026-11-20")
    expect(save().disabled).toBe(false)
    await click(save())
    expect(calls).toHaveLength(1)
    expect((calls[0] as { body: unknown }).body).toEqual({
      title: "",
      company: "Trattoria Finta",
      channel: "passaparola",
      day: "2026-11-20",
      note: null, // la nota è facoltativa: vuota non rompe nulla
    })
    view.unmount()
  })

  test("la nota si salva come scritta, senza spazi attorno", async () => {
    const calls: unknown[] = []
    ApplicationsService.addOutside = ((o: unknown) => {
      calls.push(o)
      return Promise.resolve({ data: {} })
    }) as never
    const view = await mountInRouter(
      <AddJobDialog profileId="p" initialTab="fuori" />,
    )
    await click(button("Aggiungi"))
    await type(field("fuori-azienda"), "Trattoria Finta")
    await click(
      [...body().querySelectorAll<HTMLElement>("[role=radio]")].find(
        (b) => b.textContent === "Passaparola",
      ),
    )
    const save = () => button("Salva la candidatura") as HTMLButtonElement
    await type(field("fuori-nota"), "  Mi ha segnalato Anna  ")
    await click(save())
    expect((calls[0] as { body: { note: string } }).body.note).toBe(
      "Mi ha segnalato Anna",
    )
    view.unmount()
  })

  test("una data nel futuro non si salva e il motivo è scritto", async () => {
    const view = await mountInRouter(
      <AddJobDialog profileId="p" initialTab="fuori" />,
    )
    await click(button("Aggiungi"))
    await type(field("fuori-mansione"), "Cameriere")
    await click(
      [...body().querySelectorAll<HTMLElement>("[role=radio]")].find(
        (b) => b.textContent === "Telefono",
      ),
    )
    await type(field("fuori-data"), "2999-01-01")
    expect((button("Salva la candidatura") as HTMLButtonElement).disabled).toBe(
      true,
    )
    expect(body().textContent).toContain("La data è dopo oggi")
    view.unmount()
  })
})

describe("Titolo e lettera modificabili prima di «Conferma»", () => {
  test("«Conferma» aspetta il salvataggio e poi cita l'anteprima nuova", async () => {
    const edits: unknown[] = []
    const sends: unknown[] = []
    ApplicationsService.editPreview = ((o: {
      body: { subject: string; body: string }
    }) => {
      edits.push(o)
      return asData({
        ...APP,
        preview: {
          ...APP.preview,
          id: NEW,
          subject: o.body.subject,
          body: o.body.body,
        },
      })
    }) as never
    ApplicationsService.send = ((o: unknown) => {
      sends.push(o)
      return asData({
        ...APP,
        status: "inviata",
        sent_at: "2026-12-06T10:00:00Z",
      })
    }) as never
    const view = await mountInRouter(
      <SendPreviewDialog app={APP} profileId="p" onClose={() => {}} />,
    )
    expect(body().textContent).toContain("Gentili responsabili, lettera finta.")
    await click(button("Modifica titolo e lettera"))
    expect((button("Conferma") as HTMLButtonElement).disabled).toBe(true)
    await type(field("lettera-titolo"), "Il mio titolo")
    await type(field("lettera-testo"), "La mia lettera")
    await click(button("Salva le modifiche"))
    expect(body().textContent).toContain("La mia lettera")
    expect(body().textContent).toContain("Il mio titolo")
    expect(sends).toEqual([]) // salvare non invia
    await click(button("Conferma"))
    expect(sends).toHaveLength(1)
    expect((sends[0] as { body: { preview_id: string } }).body.preview_id).toBe(
      NEW,
    )
    view.unmount()
  })

  test("una lettera vuota non si salva", async () => {
    const view = await mountInRouter(
      <SendPreviewDialog app={APP} profileId="p" onClose={() => {}} />,
    )
    await click(button("Modifica titolo e lettera"))
    await type(field("lettera-testo"), "   ")
    expect((button("Salva le modifiche") as HTMLButtonElement).disabled).toBe(
      true,
    )
    view.unmount()
  })

  test("«Lascia com'è» torna al testo di prima, senza salvare", async () => {
    const edits: unknown[] = []
    ApplicationsService.editPreview = ((o: unknown) => {
      edits.push(o)
      return asData(APP)
    }) as never
    const view = await mountInRouter(
      <SendPreviewDialog app={APP} profileId="p" onClose={() => {}} />,
    )
    await click(button("Modifica titolo e lettera"))
    await type(field("lettera-testo"), "Altro testo")
    await click(button("Lascia com'è"))
    expect(edits).toEqual([])
    expect(body().textContent).toContain("Gentili responsabili, lettera finta.")
    expect((button("Conferma") as HTMLButtonElement).disabled).toBe(false)
    view.unmount()
  })

  test("il modulo web non offre la modifica: la lettera si prepara sul sito", async () => {
    const form = {
      ...APP,
      channel: "form",
      preview: {
        ...APP.preview,
        channel: "form",
        subject: null,
        recipient: "https://lavora.finta.example/c",
      },
    } as ApplicationOut
    const view = await mountInRouter(
      <SendPreviewDialog app={form} profileId="p" onClose={() => {}} />,
    )
    expect(button("Modifica titolo e lettera")).toBeUndefined()
    view.unmount()
  })
})

describe("Elimina bozza", () => {
  test("chiede conferma e poi cancella solo quella candidatura", async () => {
    const deleted: unknown[] = []
    ApplicationsService.deleteDraft = ((o: unknown) => {
      deleted.push(o)
      return asData({ message: "Bozza eliminata" })
    }) as never
    ApplicationsService.listEvents = (() => asData([])) as never
    let gone = 0
    const view = await mountInRouter(
      <ApplicationDetail app={APP} profileId="p" onDeleted={() => gone++} />,
    )
    await click(button("Elimina bozza"))
    expect(deleted).toEqual([]) // un clic solo non cancella
    await click(button("Sì, elimina la bozza"))
    expect(deleted).toEqual([{ path: { application_id: ID } }])
    expect(gone).toBe(1)
    view.unmount()
  })

  test("il pannello usa i controlli del progetto e «Elimina bozza» sta in fondo", async () => {
    ApplicationsService.listEvents = (() => asData([])) as never
    const view = await mountInRouter(
      <ApplicationDetail app={APP} profileId="p" />,
    )
    expect(document.querySelector("select")).toBeNull() // niente menu nativo
    expect(document.querySelector('input[type="datetime-local"]')).toBeNull()
    expect(
      document.querySelector('[role="combobox"][aria-labelledby^="st-"]'),
    ).not.toBeNull()
    const all = [...document.querySelectorAll("button")]
    expect(all[all.length - 1]?.textContent).toBe("Elimina bozza")
    view.unmount()
  })

  test("una candidatura inviata non ha «Elimina bozza»", async () => {
    ApplicationsService.listEvents = (() => asData([])) as never
    const sent = {
      ...APP,
      status: "inviata",
      sent_at: "2026-12-01T10:00:00Z",
      preview: null,
    }
    const view = await mountInRouter(
      <ApplicationDetail app={sent} profileId="p" />,
    )
    expect(button("Elimina bozza")).toBeUndefined()
    view.unmount()
  })
})

describe("Inviata (segnata da te)", () => {
  test("il badge dice che l'hai segnata tu, solo per «inviata»", async () => {
    const view = await mountInRouter(
      <>
        <StatusBadge status="inviata" selfReported />
        <StatusBadge status="colloquio" selfReported />
        <StatusBadge status="inviata" />
      </>,
    )
    const texts = [...view.container.querySelectorAll("[data-status]")].map(
      (b) => b.textContent?.trim(),
    )
    expect(texts).toEqual(["Inviata (segnata da te)", "Colloquio", "Inviata"])
    view.unmount()
  })
})

describe("Canale di una candidatura fatta fuori", () => {
  test("a parole, mai il codice del server («fuori:passaparola»)", async () => {
    const { outsideChannelLabel } = await import(
      "../../src/components/Applications/eventLog"
    )
    expect(outsideChannelLabel("fuori:passaparola")).toBe("Fuori · Passaparola")
    expect(outsideChannelLabel("fuori:di_persona")).toBe("Fuori · Di persona")
    expect(outsideChannelLabel("fuori:boh")).toBe("Fuori · boh") // un canale sconosciuto non rompe la riga
  })
})
