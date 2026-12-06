// Impostazioni R9b: 10 sezioni in ordine, criteri a 4 livelli con i punti, parole del registro, dimensione del testo.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import {
  formatValue,
  freshChanges,
  type LevelRow,
  labelOfKey,
} from "../../src/components/Settings/settingsLog"
import { SECTIONS } from "../../src/components/Settings/settingsSectionList"
import {
  applyTextSize,
  readTextSize,
  saveTextSize,
} from "../../src/lib/textSize"
import { registerDom, unregisterDom } from "./dom"
import { mountInRouter } from "./router"

let LevelsTable: typeof import("../../src/components/Settings/ValutazioneSection").LevelsTable

beforeAll(async () => {
  registerDom()
  LevelsTable = (
    await import("../../src/components/Settings/ValutazioneSection")
  ).LevelsTable
})
afterAll(unregisterDom)

const rows: LevelRow[] = [
  {
    key: "w.km",
    label: "Troppo lontano",
    hint: "Oltre il raggio.",
    group: "Contro: tolgono punti",
    sign: "−",
    points: [0, 6, 12, 20],
    default: 3,
  },
  {
    key: "w.req",
    label: "Requisito obbligatorio mancante",
    hint: "Tetto.",
    group: "Tetto al punteggio",
    sign: "tetto",
    points: [100, 70, 50, 30],
    default: 2,
  },
]

describe("sezioni", () => {
  test("sono dieci, nell'ordine fisso, e il registro c'è", () => {
    expect(SECTIONS.map((s) => s.title)).toEqual([
      "Generale",
      "Fonti di ricerca",
      "Valutazione degli annunci",
      "Candidature",
      "Notifiche",
      "Intelligenza artificiale",
      "Sicurezza e privacy",
      "Manutenzione e aggiornamenti",
      "Registro delle modifiche",
      "Avanzate",
    ])
  })
})

describe("criteri a quattro livelli", () => {
  test("ogni criterio ha il suo gruppo etichettato con i punti sotto i livelli", async () => {
    const m = await mountInRouter(
      <LevelsTable
        rows={rows}
        levels={{}}
        disabled={false}
        onPick={() => {}}
      />,
    )
    const km = m.container.querySelector("[data-criterion='w.km']")
    expect(km?.textContent).toContain("Non conta0Poco−6Conta−12Molto−20")
    const req = m.container.querySelector("[data-criterion='w.req']")
    expect(req?.textContent).toContain("Non conta—Poco" + "max 70")
    expect(m.container.textContent).toContain("Tetto al punteggio")
    m.unmount()
  })

  test("senza livelli salvati vale quello di serie; un clic sceglie il livello e dice quale criterio", async () => {
    const picked: [string, number][] = []
    const m = await mountInRouter(
      <LevelsTable
        rows={rows}
        levels={{}}
        disabled={false}
        onPick={(k, l) => picked.push([k, l])}
      />,
    )
    const group = m.container.querySelector(
      "[aria-label='Quanto conta: Troppo lontano']",
    )
    const checked = group?.querySelector("[aria-checked='true']")
    expect(checked?.textContent).toContain("Molto")
    group?.querySelectorAll<HTMLButtonElement>("button")[1].click()
    expect(picked).toEqual([["w.km", 1]])
    m.unmount()
  })

  test("sola lettura: i pulsanti sono spenti", async () => {
    const m = await mountInRouter(
      <LevelsTable
        rows={rows}
        levels={{ "w.km": 1 }}
        disabled
        onPick={() => {}}
      />,
    )
    const buttons = m.container.querySelectorAll<HTMLButtonElement>("button")
    expect([...buttons].every((b) => b.disabled)).toBe(true)
    expect(
      m.container.querySelector("[data-criterion='w.km'] [aria-checked='true']")
        ?.textContent,
    ).toContain("Poco")
    m.unmount()
  })
})

describe("parole del registro", () => {
  test("un criterio si chiama col suo nome e il livello con la sua parola", () => {
    expect(labelOfKey("criteria_levels", "w.km", rows)).toBe("Troppo lontano")
    expect(formatValue("criteria_levels", "w.km", 3)).toBe("Molto")
    expect(formatValue("score_threshold", null, 8)).toBe("voto 8")
    expect(formatValue("auto_apply", null, true)).toBe("acceso")
    expect(formatValue("deadline_days", null, null)).toBe("vuoto")
  })
})

describe("toast «Salvato»", () => {
  const row = (at: string, key = "score_threshold") => ({
    id: "1",
    at,
    section: "valutazione",
    key,
    sub: null,
    before: 7,
    after: 8,
    who: "Marco",
    status: "annullabile" as const,
  })
  const now = Date.parse("2026-12-06T14:55:10Z")

  test("l'orario del server senza fuso vale UTC: una modifica di pochi secondi fa è fresca", () => {
    expect(
      freshChanges(
        [row("2026-12-06T14:55:05.123456")],
        ["score_threshold"],
        now,
      ),
    ).toHaveLength(1)
  })

  test("una modifica vecchia o di un'altra voce non fa toast; una già annullata nemmeno", () => {
    expect(
      freshChanges([row("2026-12-06T14:40:00")], ["score_threshold"], now),
    ).toHaveLength(0)
    expect(
      freshChanges(
        [row("2026-12-06T14:55:05", "followup_days")],
        ["score_threshold"],
        now,
      ),
    ).toHaveLength(0)
    expect(
      freshChanges(
        [{ ...row("2026-12-06T14:55:05"), status: "annullata" }],
        ["score_threshold"],
        now,
      ),
    ).toHaveLength(0)
  })
})

describe("dimensione del testo", () => {
  test("per utente, Normale se non c'è nulla, e si applica alla pagina", () => {
    localStorage.clear()
    expect(readTextSize("utente-uno")).toBe("normale")
    saveTextSize("utente-uno", "grande")
    expect(readTextSize("utente-uno")).toBe("grande")
    expect(readTextSize("utente-due")).toBe("normale")
    expect(document.documentElement.dataset.testo).toBe("grande")
    applyTextSize("normale")
    expect(document.documentElement.dataset.testo).toBeUndefined()
    saveTextSize("utente-uno", "normale")
    expect(readTextSize("utente-uno")).toBe("normale")
  })

  test("un valore salvato che non conosco vale Normale", () => {
    localStorage.setItem("searchjob:testo:x", "enorme")
    expect(readTextSize("x")).toBe("normale")
  })
})
