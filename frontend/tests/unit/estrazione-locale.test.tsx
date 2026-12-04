// E3b estrazione locale: «Dal tuo elenco», tetto del modello locale, note del giro, stato di NuExtract.
import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act } from "react"
import { renderToStaticMarkup } from "react-dom/server"

import {
  type KeyOut,
  type SearchRun,
  type Source,
  SourcesService,
  type UserSiteOut,
} from "../../src/client"
import SearchSummary from "../../src/components/Jobs/SearchSummary"
import {
  NUEXTRACT_COMMANDS,
  NUEXTRACT_ID,
  nuextractInstalled,
} from "../../src/components/Settings/localExtractor"
import { LocalPagesField } from "../../src/components/Sources/LimitsSection"
import LocalReadingSwitch from "../../src/components/Sources/LocalReadingSwitch"
import { localPagesValue } from "../../src/components/Sources/localPages"
import {
  activateSites,
  activationUrl,
  IN_PROPOSALS,
  IN_USE,
  NO_ADDRESS,
  NOT_READ,
  OUTCOME_REASON,
  selectable,
  siteNote,
  siteReason,
  siteTechnical,
  siteUrl,
} from "../../src/components/Sources/userSites"
import { mount } from "./dom"

const site = (over: Partial<UserSiteOut> = {}): UserSiteOut => ({
  id: "acme",
  name: "Acme",
  address: "acme.it",
  category: "Generalisti",
  outcome: "jsonld_ats",
  checked_on: "2026-12-03",
  source_status: null,
  ...over,
})

describe("Dal tuo elenco", () => {
  test("motivo in parole semplici e chi si può selezionare", () => {
    expect(siteReason(site({ address: null }))).toBe(NO_ADDRESS)
    expect(siteReason(site({ outcome: null }))).toBe(NOT_READ)
    expect(siteReason(site({ outcome: "layout" }))).toBe(OUTCOME_REASON.layout)
    // il motivo vero della verifica vince sul significato generico dell'esito
    expect(
      siteReason(site({ outcome: null, reason: "risponde HTTP 403" })),
    ).toBe("risponde HTTP 403")
    expect(selectable(site())).toBe(true)
    expect(selectable(site({ outcome: "layout" }))).toBe(true)
    expect(selectable(site({ outcome: "vietato" }))).toBe(false)
    expect(selectable(site({ outcome: null }))).toBe(false)
    expect(selectable(site({ address: null }))).toBe(false)
    expect(selectable(site({ source_status: "attiva" }))).toBe(false)
    expect(selectable(site({ source_status: "da_aggiornare" }))).toBe(false)
  })
  test("un sito tra le proposte si seleziona e lo dice", () => {
    const proposal = site({ source_status: "proposta" })
    expect(selectable(proposal)).toBe(true)
    expect(siteNote(proposal)).toBe(IN_PROPOSALS)
    expect(siteNote(site({ source_status: "attiva" }))).toBe(IN_USE)
    expect(siteNote(site({ reason: "Dati strutturati" }))).toBe(
      "Dati strutturati",
    )
  })
  test("si attiva dalla sezione lavoro della verifica, altrimenti dalla home", () => {
    expect(siteUrl("acme.it")).toBe("https://acme.it/")
    expect(siteUrl("https://acme.it/lavora")).toBe("https://acme.it/lavora")
    expect(activationUrl(site())).toBe("https://acme.it/")
    expect(activationUrl(site({ page: "https://acme.it/it/careers" }))).toBe(
      "https://acme.it/it/careers",
    )
  })
  test("solo «attiva» conta come attivata; il resto dice cosa manca", async () => {
    const added: string[] = []
    const activated: [string, string][] = []
    const classe: Record<string, string> = {
      "acme.it": "jsonld_ats",
      "layout.it": "layout",
      "costo.it": "jsonld_ats",
      "chiave.it": "api_ufficiale",
      "sparito.it": "endpoint_pubblico",
    }
    const existing: Record<string, string> = {
      "gia.it": "attiva",
      "pausa.it": "da_aggiornare",
    }
    const answer: Record<string, { status: string; reason?: string }> = {
      "acme.it": { status: "attiva" },
      "costo.it": { status: "conferma_costo" },
      "chiave.it": { status: "in_attesa_chiave" },
      "sparito.it": { status: "non_trovata", reason: "Sito non presente" },
    }
    const named = (name: string, address: string) =>
      site({ name, address, id: address })
    const result = await activateSites(
      [
        site({ page: "https://acme.it/lavora" }),
        named("Layout", "layout.it"),
        named("Già attivo", "gia.it"),
        named("In pausa", "pausa.it"),
        named("Costo", "costo.it"),
        named("Chiave", "chiave.it"),
        named("Sparito", "sparito.it"),
        named("Rotto", "rotto.it"),
      ],
      {
        addByHand: async (url) => {
          added.push(url)
          if (url.includes("rotto")) throw new Error("Il sito non risponde")
          const domain = new URL(url).hostname
          const source: Source = {
            profile_id: "p",
            kind: "sito",
            status: existing[domain] ?? "proposta",
            config: { domain, classe: classe[domain] },
          }
          return source
        },
        activate: async (domain, kind) => {
          activated.push([domain, kind])
          return answer[domain]
        },
      },
    )
    expect(added[0]).toBe("https://acme.it/lavora")
    expect(added).toHaveLength(8)
    expect(activated.map(([d]) => d)).toEqual([
      "acme.it",
      "costo.it",
      "chiave.it",
      "sparito.it",
    ])
    expect(result.active).toEqual(["Acme", "Già attivo"])
    expect(result.toLearn).toEqual(["Layout", "Costo"])
    expect(result.toFinish).toEqual([
      "In pausa: già tra le fonti, da reimparare",
      "Chiave: serve una chiave tua (vedi «Da sistemare»)",
    ])
    expect(result.failed).toEqual([
      "Sparito: Sito non presente",
      "Rotto: Il sito non risponde",
    ])
  })
  test("un sito con l'adattatore dedicato accende quella fonte, senza «Aggiungi a mano»", async () => {
    const adecco = site({
      name: "Adecco",
      address: "adecco.com",
      outcome: "adattatore",
      adapter: "agency",
    })
    expect(selectable(adecco)).toBe(true)
    expect(siteReason(adecco)).toBe(OUTCOME_REASON.adattatore)
    const calls: unknown[][] = []
    const result = await activateSites([adecco], {
      addByHand: () => Promise.reject(new Error("mai")),
      activate: async (...args) => {
        calls.push(args)
        return { status: "attiva" }
      },
    })
    expect(calls).toEqual([["adecco.com", "adattatore", "agency"]])
    expect(result.active).toEqual(["Adecco"])
  })
  test("la nota tecnica dice adattatore e pagina che serve JavaScript", () => {
    expect(
      siteTechnical(site({ outcome: "adattatore", adapter: "agency" })),
    ).toBe("adattatore · agency")
    expect(siteTechnical(site({ outcome: "layout", serve_js: true }))).toBe(
      "layout · serve JavaScript",
    )
    expect(siteTechnical(site({ outcome: null }))).toBe("non letto")
  })
  test("nessun sito scelto: nessuna richiesta", async () => {
    const result = await activateSites([], {
      addByHand: () => Promise.reject(new Error("mai")),
      activate: () => Promise.reject(new Error("mai")),
    })
    expect(result).toEqual({
      active: [],
      toLearn: [],
      toFinish: [],
      failed: [],
    })
  })
})

describe("tetto del modello locale", () => {
  test("solo interi da 0 a 200; vuoto non cambia nulla", () => {
    expect(localPagesValue("10")).toEqual({ value: 10 })
    expect(localPagesValue("0")).toEqual({ value: 0 })
    expect(localPagesValue("")).toEqual({ value: null })
    expect("error" in localPagesValue("201")).toBe(true)
    expect("error" in localPagesValue("2,5")).toBe(true)
    expect("error" in localPagesValue("dieci")).toBe(true)
  })
})

describe("note del giro", () => {
  const run = (over: Partial<SearchRun>) =>
    ({
      status: "completata",
      started_at: "2026-12-04T08:00:00Z",
      finished_at: "2026-12-04T08:10:00Z",
      ...over,
    }) as SearchRun
  test("le note sono informazioni, non errori", () => {
    const view = mount(
      <SearchSummary
        run={run({
          errors: ["Adzuna: chiave scaduta"],
          notes: ["2 fonti rinviate al giro dopo"],
        })}
      />,
    )
    const note = view.container.querySelector('[data-testid="nota-ricerca"]')
    expect(note?.textContent).toBe("2 fonti rinviate al giro dopo")
    expect(note?.classList.contains("text-muted-foreground")).toBe(true)
    expect(note?.classList.contains("text-warning")).toBe(false)
    const error = [...view.container.querySelectorAll("span")].find(
      (s) => s.textContent === "Adzuna: chiave scaduta",
    )
    expect(error?.classList.contains("text-warning")).toBe(true)
    view.unmount()
  })
  test("nessuna nota: niente righe in più", () => {
    const html = renderToStaticMarkup(<SearchSummary run={run({})} />)
    expect(html).not.toContain("nota-ricerca")
  })
})

describe("NuExtract", () => {
  const key = (over: Partial<KeyOut>) =>
    ({
      service: "ollama",
      checked_at: "2026-12-04T08:00:00Z",
      offers: [],
      ...over,
    }) as KeyOut
  test("installato solo se la Verifica di Ollama lo trova", () => {
    expect(nuextractInstalled([])).toBeNull()
    expect(nuextractInstalled([key({ checked_at: null })])).toBeNull()
    expect(nuextractInstalled([key({ service: "openai" })])).toBeNull()
    expect(nuextractInstalled([key({})])).toBe(false)
    expect(
      nuextractInstalled([key({ offers: [{ id: NUEXTRACT_ID, ok: false }] })]),
    ).toBe(false)
    expect(
      nuextractInstalled([key({ offers: [{ id: NUEXTRACT_ID, ok: true }] })]),
    ).toBe(true)
  })
  test("i comandi usano i nomi veri del catalogo e del Modelfile", () => {
    const root = join(import.meta.dir, "../../..")
    const models = readFileSync(join(root, "catalog/models.yaml"), "utf8")
    const modelfile = readFileSync(
      join(root, "roles/estrattore/nuextract.Modelfile"),
      "utf8",
    )
    expect(models).toContain(`id: "${NUEXTRACT_ID}"`)
    for (const cmd of NUEXTRACT_COMMANDS) expect(modelfile).toContain(cmd)
    expect(`${NUEXTRACT_COMMANDS[1].split(" ")[2]}:latest`).toBe(NUEXTRACT_ID)
  })
})

describe("salvataggi falliti tornano al valore salvato", () => {
  const typeIn = (input: HTMLInputElement, text: string) => {
    const setter = Object.getOwnPropertyDescriptor(
      Object.getPrototypeOf(input),
      "value",
    )?.set
    act(() => {
      input.focus() // happy-dom: React legge il cambio dal campo attivo (keyup)
      setter?.call(input, text)
      input.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true }))
    })
  }
  test("tetto: un errore del server rimette il valore di prima", () => {
    const saved: number[] = []
    const view = mount(
      <LocalPagesField
        value={10}
        disabled={false}
        onSave={(n, revert) => {
          saved.push(n)
          revert()
        }}
      />,
    )
    const input = view.container.querySelector("input") as HTMLInputElement
    typeIn(input, "50")
    expect(input.value).toBe("50")
    act(() => {
      input.focus()
      input.blur()
    })
    expect(saved).toEqual([50])
    expect(input.value).toBe("10")
    view.unmount()
  })
  test("«Leggi con il modello locale»: PATCH fallita → l'interruttore torna spento", async () => {
    const original = SourcesService.setSourceStatus
    let calls = 0
    SourcesService.setSourceStatus = (() => {
      calls += 1
      return Promise.reject(new Error("rete giù"))
    }) as typeof original
    const qc = new QueryClient({
      defaultOptions: { mutations: { retry: false } },
    })
    const view = mount(
      <QueryClientProvider client={qc}>
        <LocalReadingSwitch
          source={{
            id: "s1",
            profile_id: "p",
            kind: "recipe_page",
            config: {},
          }}
          onDone={() => {}}
        />
      </QueryClientProvider>,
    )
    const box = view.container.querySelector(
      '[role="switch"]',
    ) as HTMLButtonElement
    await act(async () => {
      box.click()
    })
    await act(async () => {
      await new Promise((r) => setTimeout(r, 0))
    })
    SourcesService.setSourceStatus = original // prima dei controlli: niente finto negli altri test
    view.unmount()
    expect(calls).toBe(1)
    expect(box.getAttribute("aria-checked")).toBe("false")
  })
})
