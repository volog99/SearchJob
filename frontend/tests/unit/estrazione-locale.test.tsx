// E3b estrazione locale: «Dal tuo elenco», tetto del modello locale, note del giro, stato di NuExtract.
import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"
import { renderToStaticMarkup } from "react-dom/server"

import type { KeyOut, SearchRun, Source, UserSiteOut } from "../../src/client"
import SearchSummary from "../../src/components/Jobs/SearchSummary"
import {
  NUEXTRACT_COMMANDS,
  NUEXTRACT_ID,
  nuextractInstalled,
} from "../../src/components/Settings/localExtractor"
import { localPagesValue } from "../../src/components/Sources/localPages"
import {
  activateSites,
  NO_ADDRESS,
  NOT_READ,
  OUTCOME_REASON,
  selectable,
  siteReason,
  siteUrl,
} from "../../src/components/Sources/userSites"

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
    expect(selectable(site())).toBe(true)
    expect(selectable(site({ outcome: "layout" }))).toBe(true)
    expect(selectable(site({ outcome: "vietato" }))).toBe(false)
    expect(selectable(site({ outcome: null }))).toBe(false)
    expect(selectable(site({ address: null }))).toBe(false)
    expect(selectable(site({ source_status: "attiva" }))).toBe(false)
  })
  test("indirizzo nudo → pagina iniziale del sito", () => {
    expect(siteUrl("acme.it")).toBe("https://acme.it/")
    expect(siteUrl("https://acme.it/lavora")).toBe("https://acme.it/lavora")
  })
  test("attiva subito i siti senza AI, lascia tra le proposte quelli da imparare", async () => {
    const added: string[] = []
    const activated: [string, string][] = []
    const classe: Record<string, string> = {
      "https://acme.it/": "jsonld_ats",
      "https://layout.it/": "layout",
      "https://gia.it/": "jsonld_ats",
      "https://sparito.it/": "endpoint_pubblico",
    }
    const result = await activateSites(
      [
        site(),
        site({ name: "Layout", address: "layout.it", outcome: "layout" }),
        site({ name: "Già attivo", address: "gia.it" }),
        site({ name: "Sparito", address: "sparito.it" }),
        site({ name: "Rotto", address: "rotto.it" }),
      ],
      {
        addByHand: async (url) => {
          added.push(url)
          if (url.includes("rotto")) throw new Error("Il sito non risponde")
          const domain = new URL(url).hostname
          const source: Source = {
            profile_id: "p",
            kind: "sito",
            status: url.includes("gia") ? "attiva" : "proposta",
            config: { domain, classe: classe[url] },
          }
          return source
        },
        activate: async (domain, kind) => {
          activated.push([domain, kind])
          return domain === "sparito.it"
            ? { status: "non_trovata", reason: "Sito non presente" }
            : { status: "attiva" }
        },
      },
    )
    expect(added).toHaveLength(5)
    expect(activated).toEqual([
      ["acme.it", "jsonld_ats"],
      ["sparito.it", "endpoint_pubblico"],
    ])
    expect(result.active).toEqual(["Acme", "Già attivo"])
    expect(result.toLearn).toEqual(["Layout"])
    expect(result.failed).toEqual([
      "Sparito: Sito non presente",
      "Rotto: Il sito non risponde",
    ])
  })
  test("nessun sito scelto: nessuna richiesta", async () => {
    const result = await activateSites([], {
      addByHand: () => Promise.reject(new Error("mai")),
      activate: () => Promise.reject(new Error("mai")),
    })
    expect(result).toEqual({ active: [], toLearn: [], failed: [] })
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
    const html = renderToStaticMarkup(
      <SearchSummary
        run={run({
          errors: ["Adzuna: chiave scaduta"],
          notes: ["2 fonti rinviate al giro dopo"],
        })}
      />,
    )
    expect(html).toContain('class="block text-warning">Adzuna')
    expect(html).toMatch(
      /class="block text-muted-foreground" data-testid="nota-ricerca">2 fonti rinviate/,
    )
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
