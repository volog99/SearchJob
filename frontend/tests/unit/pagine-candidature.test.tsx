// Difetti della prova guidata del 10/11/2026 (Obblighi, Aziende, Contatti, Candidature, Risultati, Offerte).
import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"
import {
  QueryClient,
  QueryClientProvider,
  QueryObserver,
} from "@tanstack/react-query"
import type { ReactNode } from "react"
import { renderToStaticMarkup } from "react-dom/server"

import type { ContactRow } from "../../src/client"
import Debrief, {
  debriefSaved,
} from "../../src/components/Applications/Debrief"
import {
  foundBy,
  outcomeText,
  preparedSummary,
} from "../../src/components/Companies/companyText"
import {
  deadlineText,
  forgetContact,
} from "../../src/components/Contacts/contactRows"
import { groupsNote } from "../../src/components/Insights/groupsNote"
import SummonsList from "../../src/components/Obligations/SummonsList"
import OfferEditor from "../../src/components/Offers/OfferEditor"
import {
  benefitsText,
  parseBenefits,
  presetValue,
} from "../../src/components/Offers/offerForm"
import { formatDate, formatDateTime } from "../../src/lib/dates"
import { plural } from "../../src/lib/italian"

const SRC = join(import.meta.dir, "../../src")

function withCache(seed: [unknown[], unknown][], node: ReactNode) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: Infinity } },
  })
  for (const [key, data] of seed) qc.setQueryData(key, data)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>{node}</QueryClientProvider>,
  )
}

describe("testi in italiano", () => {
  test("plurali: «1 contatto», «2 contatti», «0 contatti»", () => {
    expect(plural(1, "contatto", "contatti")).toBe("1 contatto")
    expect(plural(2, "contatto", "contatti")).toBe("2 contatti")
    expect(plural(0, "contatto", "contatti")).toBe("0 contatti")
  })

  test("data e ora di Roma, d'inverno e d'estate, anche senza fuso (salvata in UTC)", () => {
    expect(formatDateTime("2026-11-20T09:00:00Z")).toBe("20/11/2026, 10:00")
    expect(formatDateTime("2026-11-20T09:00:00")).toBe("20/11/2026, 10:00")
    expect(formatDateTime("2026-07-01T08:30:00+00:00")).toBe(
      "01/07/2026, 10:30",
    )
  })

  test("solo data nel giorno di Roma: le 23:30 UTC sono già il giorno dopo", () => {
    expect(formatDate("2026-11-23T23:30:00")).toBe("24/11/2026")
    expect(formatDate("2026-11-24")).toBe("24/11/2026")
    expect(formatDate("")).toBe("")
  })

  test("origine e esito delle aziende senza codici in chiaro", () => {
    expect(foundBy(["manual", "osm"])).toBe("a mano, OpenStreetMap")
    expect(outcomeText("da_richiamare")).toBe("da richiamare")
    expect(outcomeText("email rimbalzata")).toBe("email rimbalzata")
  })
})

describe("Obblighi: convocazioni salvate", () => {
  const PID = "p1"
  test("la convocazione aggiunta compare con data di Roma, ente e stato", () => {
    const html = withCache(
      [
        [
          ["summons", PID],
          [
            {
              id: "s1",
              profile_id: PID,
              at: "2099-11-20T09:00:00",
              place: "CPI di Bergamo",
              note: "portare il documento",
              done: false,
            },
          ],
        ],
      ],
      <SummonsList profileId={PID} />,
    )
    expect(html).toContain("20/11/2099, 10:00")
    expect(html).toContain("CPI di Bergamo")
    expect(html).toContain("programmata")
    expect(html).toContain("Segna fatta")
  })

  test("senza convocazioni lo stato vuoto dice cosa fare", () => {
    const html = withCache(
      [[["summons", PID], []]],
      <SummonsList profileId={PID} />,
    )
    expect(html).toContain("Nessuna convocazione")
    expect(html).toContain("Aggiungi convocazione")
  })
})

describe("Aziende: «Prepara selezionate» dice dove sono finite", () => {
  test("solo aziende senza email: niente «pronte in Da inviare»", () => {
    const r = preparedSummary([{ status: "manual" }])
    expect(r.text).not.toContain("pronte")
    expect(r.text).toContain("1 azienda senza email")
    expect(r.text).toContain("Da contattare a mano")
    expect(r.tab).toBe("mano")
    expect(r.kind).not.toBe("success")
  })

  test("bozze pronte e lettere da sistemare", () => {
    const r = preparedSummary([
      { status: "draft" },
      { status: "draft" },
      { status: "intervento" },
    ])
    expect(r.kind).toBe("success")
    expect(r.text).toContain("2 lettere pronte")
    expect(r.text).toContain("1 lettera da sistemare")
    expect(r.tab).toBe("invio")
  })

  test("nessuna azienda preparata: niente successo", () => {
    const r = preparedSummary([])
    expect(r.kind).toBe("error")
    expect(r.tab).toBeNull()
  })
})

describe("Contatti", () => {
  const row = (extra: Partial<ContactRow>) =>
    ({ id: "c", title: "x", ...extra }) as ContactRow

  test("la colonna Scadenza mostra il promemoria", () => {
    expect(deadlineText(row({ next_reminder: "2026-11-24T08:00:00Z" }))).toBe(
      "24/11/2026 (promemoria)",
    )
    expect(deadlineText(row({ expires_at: "2027-02-08T08:00:00Z" }))).toBe(
      "08/02/2027 (si cancella)",
    )
    expect(deadlineText(row({}))).toBe("—")
  })

  test("dopo l'eliminazione la scheda del contatto non si ricarica", async () => {
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    })
    let calls = 0
    const observer = new QueryObserver(qc, {
      queryKey: ["contact", "c1"],
      queryFn: async () => {
        calls += 1
        return { id: "c1" }
      },
    })
    const stop = observer.subscribe(() => {})
    await new Promise((r) => setTimeout(r, 10))
    expect(calls).toBe(1)
    forgetContact(qc, "c1")
    await new Promise((r) => setTimeout(r, 10))
    expect(calls).toBe(1)
    expect(
      qc.getQueryCache().find({ queryKey: ["contact", "c1"] }),
    ).toBeUndefined()
    stop()
  })
})

describe("Candidature", () => {
  test("la riflessione salvata resta visibile", () => {
    const html = withCache(
      [
        [["stories", "p1"], []],
        [
          ["debriefs", "a1"],
          [
            {
              id: "d1",
              application_id: "a1",
              domande: ["Perché questo lavoro?"],
              bene: "Ho parlato del magazzino",
              migliorare: "Arrivare prima",
              storie_usate: [],
              created_at: "2026-11-10T09:00:00Z",
            },
          ],
        ],
      ],
      <Debrief appId="a1" profileId="p1" />,
    )
    expect(html).toContain("Ho parlato del magazzino")
    expect(html).toContain("Perché questo lavoro?")
    expect(html).toContain("10/11/2026")
  })

  test("il messaggio parla della Banca risposte solo se ci sono domande", () => {
    expect(debriefSaved(0)).toBe("Riflessione salvata")
    expect(debriefSaved(2)).toContain("Banca risposte")
  })

  test("il dettaglio aperto sta nell'URL: Indietro lo chiude", () => {
    const src = readFileSync(
      join(SRC, "routes/_layout/candidature.tsx"),
      "utf8",
    )
    expect(src).not.toMatch(/useState<string \| null>/)
    expect(src).toMatch(/search:\s*\(s\)\s*=>\s*\(\{\s*\.\.\.s,\s*app:/)
  })
})

describe("Risultati: KPI e gruppi coerenti", () => {
  test("se i gruppi contano meno candidature, lo spiega", () => {
    const note = groupsNote(6, [{ n: 3 }, { n: 1 }])
    expect(note).toContain("4 candidature su 6 inviate")
    expect(groupsNote(1, [])).toContain("0 candidature su 1 inviata")
    expect(groupsNote(4, [{ n: 4 }])).toBeNull()
  })
})

describe("Offerte: il modulo rilegge i valori salvati", () => {
  test("contratto in minuscolo = scelta dell'elenco, non «Altro…»", () => {
    expect(presetValue("tempo indeterminato", ["Tempo indeterminato"])).toBe(
      "Tempo indeterminato",
    )
    expect(presetValue("Co.co.co.", ["Tempo indeterminato"])).toBe("Co.co.co.")
    expect(presetValue("", ["Tempo indeterminato"])).toBe("")
  })

  test("welfare e benefit: dal salvato al testo e ritorno", () => {
    const list = [
      { nome: "Buoni pasto", valore_mese: 8 },
      { nome: "Mensa" },
      { nome: "Welfare", valore_mese: 50.5 },
    ]
    expect(benefitsText(list)).toBe("Buoni pasto: 8\nMensa\nWelfare: 50,5")
    expect(
      parseBenefits("Buoni pasto: 8\nMensa\n\nWelfare 50,5 €/mese"),
    ).toEqual(list)
    expect(parseBenefits("")).toEqual([])
  })

  test("il modulo di modifica mostra contratto e benefit salvati", () => {
    const html = withCache(
      [],
      <OfferEditor
        appId="a1"
        details={{
          contratto: "tempo indeterminato",
          benefit: [{ nome: "Buoni pasto", valore_mese: 8 }],
        }}
        onClose={() => {}}
      />,
    )
    expect(html).toMatch(/<option value="Tempo indeterminato" selected="">/)
    expect(html).not.toContain("Valore scritto a mano")
    expect(html).toContain("Buoni pasto: 8")
  })
})
