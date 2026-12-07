// «Impara un sito» (F56): la logica pura della finestra, senza rete e senza browser.
import { describe, expect, test } from "bun:test"

import { diffCorrection } from "../../src/components/Sources/Learn/CorrectForm"
import { sortedPreview } from "../../src/components/Sources/Learn/LearnPreview"
import {
  answersFor,
  badgeOf,
  fullAddress,
  isFinal,
  mergeEvents,
  nextDelay,
  questionKind,
  recipeLines,
  rowSummary,
  sessionText,
} from "../../src/components/Sources/Learn/learnState"

const ev = (n: number) => ({
  n,
  at: "2026-12-07T10:00:00Z",
  text: `passo ${n}`,
})
const base = {
  source_id: "s1",
  status: "lettura",
  step: "lettura",
  question: null,
  needs_attention: false,
  window_open: true,
  can_resume: false,
  captchas: 0,
  session_saved: false,
  session_expires: null,
  captchas_30d: 0,
  events: [],
  last_n: 0,
  preview: [],
  reason: "",
}

describe("diario", () => {
  test("le righe si uniscono per numero, in ordine, senza doppioni", () => {
    const merged = mergeEvents([ev(1), ev(2)], [ev(2), ev(3)])
    expect(merged.map((e) => e.n)).toEqual([1, 2, 3])
  })
  test("due risposte che si accavallano non duplicano nulla", () => {
    const once = mergeEvents([], [ev(3), ev(1)])
    expect(mergeEvents(once, [ev(1)]).map((e) => e.n)).toEqual([1, 3])
  })
})

describe("domande", () => {
  test("si riconosce il tipo dal testo del backend", () => {
    const q = (s: string) => questionKind(s)
    expect(q("Accedi al sito nella finestra che si è aperta (se compare")).toBe(
      "login",
    )
    expect(q("Risolvi il CAPTCHA nella finestra del browser")).toBe("captcha")
    expect(q("La cassaforte è chiusa: sbloccala")).toBe("vault")
    expect(
      q(
        "La pagina di accesso non è sul sito della fonte. Apro questo indirizzo? https://x.example/a",
      ),
    ).toBe("domain")
    expect(q("Imparare la lettura costa circa 4200 token: confermi?")).toBe(
      "cost",
    )
    expect(q("Non vedo l'accesso. Vuoi riprovare?")).toBe("retry")
    expect(q("Una domanda mai vista")).toBe("other")
    expect(questionKind(null)).toBe("none")
  })
  test("l'indirizzo completo si legge intero, anche con la query", () => {
    const url = "https://accesso-altrove.example/entra/lungo/percorso?x=1&y=2"
    expect(fullAddress(`La pagina... Apro questo indirizzo? ${url}`)).toBe(url)
    expect(fullAddress("nessun indirizzo qui")).toBe("")
  })
  test("l'indirizzo non si porta dietro la punteggiatura della frase (R10a)", () => {
    const url = "https://accesso-altrove.example/entra?x=1"
    for (const tail of [".", "?", ",", ")", ".)", "!", ";", "»", "…"])
      expect(fullAddress(`Apro questo indirizzo: ${url}${tail}`)).toBe(url)
    // ciò che fa parte dell'indirizzo resta: la barra finale e la query
    expect(fullAddress("Apro https://a.example/dir/ ok")).toBe(
      "https://a.example/dir/",
    )
    expect(fullAddress("Apro https://a.example/p?q=1&r=2.")).toBe(
      "https://a.example/p?q=1&r=2",
    )
  })
  test("CAPTCHA: nessun pulsante che lo risolva, solo la riserva", () => {
    const labels = answersFor("captcha", "").map((a) => a.label.toLowerCase())
    expect(labels.some((l) => l.includes("risolvi"))).toBe(false)
    expect(labels).toContain("l'ho risolto, riprendi")
  })
  test("dominio diverso: «Sì» solo con un indirizzo https intero", () => {
    const yes = (u: string) =>
      answersFor("domain", u).some((a) => a.answer === "si")
    expect(yes("https://altro.example/entra")).toBe(true)
    expect(yes("http://altro.example/entra")).toBe(false)
    expect(yes("")).toBe(false)
    expect(answersFor("domain", "").some((a) => a.answer === "no")).toBe(true)
  })
  test("costo, accesso e riprova hanno i loro pulsanti", () => {
    expect(answersFor("cost", "").map((a) => a.answer)).toEqual(["si", "no"])
    expect(answersFor("login", "").map((a) => a.answer)).toEqual(["fatto"])
    expect(answersFor("retry", "").map((a) => a.answer)).toEqual(["riprova"])
    expect(answersFor("vault", "")).toEqual([])
  })
})

describe("stato", () => {
  test("badge per ogni stato", () => {
    const l = (status: string, extra = {}) =>
      badgeOf({ ...base, status, ...extra }).label
    expect(l("avvio")).toBe("Sto partendo")
    expect(l("lettura")).toBe("Sto leggendo il sito")
    expect(l("accesso", { question: "Accedi", needs_attention: true })).toBe(
      "In attesa di te",
    )
    expect(l("in_pausa")).toBe("In pausa")
    expect(l("anteprima", { needs_attention: true })).toBe(
      "Ricetta pronta: controlla",
    )
    expect(l("finita")).toBe("Istruzioni pronte")
    expect(l("errore")).toBe("Non riuscito")
    expect(l("annullata")).toBe("Annullato")
  })
  test("gli stati finali fermano il polling", () => {
    expect(["finita", "errore", "annullata"].every(isFinal)).toBe(true)
    expect(isFinal("lettura")).toBe(false)
    expect(nextDelay("lettura", true)).toBe(1500)
    expect(nextDelay("lettura", false)).toBe(15000)
    expect(nextDelay("finita", true)).toBeNull()
  })
})

describe("sessione", () => {
  test("data di scadenza, nessuna data, nessuna sessione", () => {
    expect(
      sessionText({
        ...base,
        session_saved: true,
        session_expires: "2027-01-05T10:00:00Z",
      }),
    ).toContain("5 gen")
    expect(sessionText({ ...base, session_saved: true })).toBe(
      "sessione salvata, valida finché non chiudi la sessione",
    )
    expect(sessionText({ ...base, session_saved: false })).toBe(
      "Accesso da rifare",
    )
  })
  test("riga della fonte: stato e pulsante", () => {
    expect(rowSummary({ ...base, status: "lettura" })?.label).toBe(
      "Sto imparando",
    )
    expect(
      rowSummary({ ...base, status: "accesso", needs_attention: true })?.button,
    ).toBe("Rispondi e riprendi")
    expect(rowSummary({ ...base, status: "anteprima" })?.label).toBe(
      "Da confermare",
    )
    expect(
      rowSummary({ ...base, status: "in_pausa", can_resume: true })?.button,
    ).toBe("Riprendi")
    expect(rowSummary({ ...base, status: "finita" })).toBeNull()
  })
})

describe("istruzioni imparate", () => {
  test("in parole: cosa ha trovato, i selettori a parte", () => {
    const lines = recipeLines({
      list_item: "li.job",
      fields: { title: { css: "a" }, url: { css: "a", attr: "href" } },
      pagination: { next: "a.next", max_pages: 2 },
      login: { url: "https://x.example/entra", logged_in: "a.esci" },
    })
    expect(lines.map((l) => l.label)).toEqual([
      "Accesso",
      "Elenco",
      "Titolo",
      "Link all'annuncio",
      "Pagine",
    ])
    expect(lines.every((l) => !l.text.includes("li.job"))).toBe(true)
    expect(lines[1].css).toBe("li.job")
  })
  test("senza ricetta non c'è nulla da mostrare", () => {
    expect(recipeLines(null)).toEqual([])
  })
})

describe("correggi a mano e anteprima", () => {
  const recipe = {
    list_item: "li.job",
    fields: {
      title: { css: "a", attr: "text" },
      url: { css: "a", attr: "href" },
    },
    login: { url: "https://x.example/entra", logged_in: "a.esci" },
  }
  const same = {
    list_item: "li.job",
    title: "a",
    url: "a",
    pagination_next: "",
    logged_in: "a.esci",
  }
  test("si manda solo ciò che è cambiato", () => {
    expect(
      diffCorrection(
        recipe,
        same,
        "https://x.example/entra",
        "https://x.example/entra",
      ),
    ).toEqual({})
    expect(
      diffCorrection(
        recipe,
        { ...same, title: "h2 a", location: ".luogo" },
        "https://x.example/entra",
        "https://x.example/entra",
      ),
    ).toEqual({
      fields: {
        title: { css: "h2 a", attr: "text" },
        location: { css: ".luogo", attr: "text" },
      },
    })
  })
  test("l'indirizzo di partenza non è un campo: nessuna chiave lo porta", () => {
    const out = diffCorrection(
      recipe,
      same,
      "https://altro.example/x",
      "https://x.example/entra",
    )
    expect(Object.keys(out)).toEqual(["login_url"])
    expect("start_url" in out).toBe(false)
  })
  test("l'anteprima va dal più recente; senza data resta in coda, in ordine di lettura", () => {
    const rows = sortedPreview([
      { title: "a" },
      { title: "b", date: "2026-12-03" },
      { title: "c", date: "2026-12-05" },
    ])
    expect(rows.map((r) => r.title)).toEqual(["c", "b", "a"])
  })
})
