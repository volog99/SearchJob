// T7: il riquadro «Controlla l'azienda» è un aiuto in più: se non si carica non mostra avvisi sopra la pagina.
import { afterAll, beforeAll, expect, spyOn, test } from "bun:test"
import {
  QueryCache,
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query"
import { AxiosError, AxiosHeaders } from "axios"
import { act } from "react"
import { toast } from "sonner"

import { JobsService } from "../../src/client"
import { onQueryError } from "../../src/lib/apiErrors"
import { mount, registerDom, unregisterDom } from "./dom"

beforeAll(registerDom)
afterAll(unregisterDom)

const notFound = () =>
  new AxiosError("Request failed", "ERR_BAD_REQUEST", undefined, undefined, {
    status: 404,
    statusText: "",
    headers: {},
    config: { headers: new AxiosHeaders() },
    data: { detail: "Annuncio non trovato" },
  })

test("se i controlli dell'azienda non si caricano, nessun avviso copre la pagina", async () => {
  const { default: CompanyCheck } = await import(
    "../../src/components/Jobs/CompanyCheck"
  )
  const read = spyOn(JobsService, "jobCompany").mockImplementation((() =>
    Promise.reject(notFound())) as never)
  const shown = spyOn(toast, "error")
  const qc = new QueryClient({
    queryCache: new QueryCache({ onError: onQueryError }),
    defaultOptions: { queries: { retry: false } },
  })
  const view = mount(
    <QueryClientProvider client={qc}>
      <CompanyCheck profileId="p" jobId="j" />
    </QueryClientProvider>,
  )
  await act(async () => {
    await new Promise((r) => setTimeout(r, 0))
  })
  expect(read).toHaveBeenCalled()
  expect(shown).not.toHaveBeenCalled()
  expect(view.container.textContent).toBe("")
  view.unmount()
  read.mockRestore()
  shown.mockRestore()
})
