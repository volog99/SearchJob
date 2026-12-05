// Allegati dell'annuncio (spec JS e formati §6): si cercano solo su richiesta, l'errore di un file resta sotto quel
// file e gli altri si salvano lo stesso. Servizio finto: nessuna richiesta vera.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"

import { type JobAttachmentsOut, JobAttachmentsService } from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let JobAttachments: typeof import("../../src/components/Jobs/JobAttachments").default

beforeAll(async () => {
  registerDom()
  JobAttachments = (await import("../../src/components/Jobs/JobAttachments"))
    .default
})
afterAll(unregisterDom)

const FOUND: JobAttachmentsOut = {
  searched: true,
  items: [
    {
      url: "https://ente-finto.it/macro.docx",
      name: "macro.docx",
      label: "Modulo",
    },
    {
      url: "https://ente-finto.it/bando.pdf",
      name: "bando.pdf",
      label: "Bando",
    },
  ],
}
// i metodi statici di una classe non sono enumerabili: lo spread non li copierebbe
const original = {
  jobAttachments: JobAttachmentsService.jobAttachments,
  searchJobAttachments: JobAttachmentsService.searchJobAttachments,
  saveJobAttachment: JobAttachmentsService.saveJobAttachment,
}
const asData = <T,>(data: T) => Promise.resolve({ data }) as never

describe("Allegati dell'annuncio", () => {
  test("aprire il dettaglio non cerca nulla; senza link e senza allegati la sezione non c'è", async () => {
    let searched = 0
    JobAttachmentsService.jobAttachments = (() =>
      asData({ searched: false, items: [] })) as never
    JobAttachmentsService.searchJobAttachments = (() => {
      searched += 1
      return asData(FOUND)
    }) as never
    const view = await mountInRouter(
      <JobAttachments profileId="p" jobId="j" hasUrl={false} />,
    )
    expect(view.container.textContent).not.toContain("Allegati")
    await view.rerender(<JobAttachments profileId="p" jobId="j" hasUrl />)
    expect(view.container.textContent).toContain("Cerca allegati nella pagina")
    expect(searched).toBe(0)
    view.unmount()
    Object.assign(JobAttachmentsService, original)
  })

  test("un file rifiutato mostra il motivo solo sotto di sé, l'altro si salva", async () => {
    JobAttachmentsService.jobAttachments = (() => asData(FOUND)) as never
    JobAttachmentsService.saveJobAttachment = ((opts: {
      body: { url: string }
    }) =>
      opts.body.url.endsWith("macro.docx")
        ? Promise.reject({
            response: {
              status: 422,
              data: { detail: "Il documento contiene macro: non si salva" },
            },
          })
        : asData({ ...FOUND.items[1], document_id: "d1" })) as never
    const view = await mountInRouter(
      <JobAttachments profileId="p" jobId="j" hasUrl />,
    )
    const buttons = () =>
      [...view.container.querySelectorAll("button")].filter((b) =>
        b.textContent?.includes("Salva nei documenti"),
      )
    expect(buttons()).toHaveLength(2)
    await act(async () => buttons()[0].click())
    await flush()
    const items = view.container.querySelectorAll("li")
    expect(items[0].textContent).toContain("contiene macro")
    expect(items[1].textContent).not.toContain("macro")
    await act(async () => buttons()[1].click())
    await flush()
    expect(items[1].textContent).toContain("Nei documenti")
    expect(items[0].textContent).toContain("contiene macro") // resta finché non si riprova
    view.unmount()
    Object.assign(JobAttachmentsService, original)
  })
})
