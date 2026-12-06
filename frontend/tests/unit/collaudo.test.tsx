// Finestra del collaudo (spec 2026-12-05-finestra-collaudo): esiti, avanzamento, filtri, incolla, colonna in sola
// lettura, stati vuoti e colori solo nel tema.
import { afterAll, beforeAll, describe, expect, spyOn, test } from "bun:test"
import { readdirSync, readFileSync } from "node:fs"
import { join } from "node:path"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act, type ReactNode } from "react"

import {
  type CollaudoAttempt,
  type CollaudoItem,
  CollaudoService,
} from "../../src/client"
import ColumnPanel from "../../src/components/Collaudo/ColumnPanel"
import ItemRow from "../../src/components/Collaudo/ItemRow"
import {
  activeCount,
  applyAttempt,
  applyFilters,
  changedIds,
  checkShot,
  checkShotFile,
  type Filters,
  imagesOf,
  isDone,
  NO_FILTERS,
  progress,
  type States,
} from "../../src/components/Collaudo/model"
import ShotPicker from "../../src/components/Collaudo/ShotPicker"
import { K } from "../../src/lib/queryKeys"
import { mount, registerDom, unregisterDom } from "./dom"

beforeAll(registerDom)
afterAll(unregisterDom)

const item = (id: string, patch: Partial<CollaudoItem> = {}): CollaudoItem => ({
  id,
  g: "G01",
  pagina: "Pannello",
  elemento: `Voce ${id}`,
  tipo: "pulsante",
  passi: ["Apri la pagina"],
  atteso: "Si apre",
  esterno: "no",
  api: "",
  noti: "",
  tolta: false,
  ...patch,
})

let n = 0
const attempt = (
  voce: string,
  colonna: "carlo" | "capo",
  esito: CollaudoAttempt["esito"],
  patch: Partial<CollaudoAttempt> = {},
): CollaudoAttempt => {
  n += 1
  return {
    voce,
    colonna,
    esito,
    prova: n,
    inizio: "2026-12-05T13:30:00Z",
    fine: "2026-12-05T13:32:00Z",
    inizio_stimato: false,
    monitor_parziale: false,
    ...patch,
  }
}
const states = (...list: CollaudoAttempt[]): States =>
  list.reduce<States>((s, a) => applyAttempt(s, a), {})

describe("esiti e avanzamento", () => {
  test("«fatta» = ok, difetto, saltata, tolta; attesa e bloccata no", () => {
    expect(isDone("ok")).toBe(true)
    expect(isDone("difetto")).toBe(true)
    expect(isDone("saltata")).toBe(true)
    expect(isDone("tolta")).toBe(true)
    expect(isDone("attesa")).toBe(false)
    expect(isDone("bloccata")).toBe(false)
    expect(isDone("da_fare")).toBe(false)
  })

  test("avanzamento per colonna: fatte, difetti e attese", () => {
    const items = ["A", "B", "C", "D", "E"].map((id) => item(id))
    const s = states(
      attempt("A", "carlo", "ok"),
      attempt("B", "carlo", "difetto"),
      attempt("C", "carlo", "attesa"),
      attempt("D", "carlo", "bloccata"),
      attempt("A", "capo", "ok"),
    )
    expect(progress(items, s, "carlo")).toEqual({
      done: 2,
      total: 5,
      defects: 1,
      waiting: 2,
    })
    expect(progress(items, s, "capo")).toEqual({
      done: 1,
      total: 5,
      defects: 0,
      waiting: 0,
    })
  })

  test("senza esiti e senza voci non si rompe nulla", () => {
    expect(progress([], {}, "carlo")).toEqual({
      done: 0,
      total: 0,
      defects: 0,
      waiting: 0,
    })
    expect(applyFilters([], {}, NO_FILTERS)).toEqual([])
  })

  test("una voce tolta vale «tolta» in tutte e due le colonne", () => {
    const items = [item("A", { tolta: true }), item("B")]
    expect(progress(items, {}, "capo").done).toBe(1)
  })

  test("una prova più vecchia non fa tornare indietro lo stato", () => {
    const first = attempt("A", "carlo", "difetto")
    const second = attempt("A", "carlo", "ok")
    const s = applyAttempt(applyAttempt({}, second), first)
    expect(s.A?.carlo?.esito).toBe("ok")
  })
})

describe("filtri", () => {
  const items = [
    item("AVV-01", { elemento: "Avvia SearchJob", pagina: "Avvio" }),
    item("AVV-02", {
      elemento: "Ferma",
      esterno: "INVIO",
      passi: ["Premi stop"],
    }),
    item("RIC-01", { elemento: "Ricerca", esterno: "rete", pagina: "Ricerca" }),
    item("RIC-02", { elemento: "Mappa", esterno: "AI" }),
  ]
  const s = states(
    attempt("AVV-01", "carlo", "ok"),
    attempt("AVV-02", "carlo", "difetto", { nota: "il processo resta vivo" }),
    attempt("AVV-02", "capo", "attesa"),
    attempt("RIC-01", "capo", "ok"),
  )
  const ids = (f: Partial<Filters>, changed?: Set<string>) =>
    applyFilters(items, s, { ...NO_FILTERS, ...f }, changed).map((i) => i.id)

  test("senza filtri tutte le voci, nell'ordine ricevuto", () => {
    expect(ids({})).toEqual(["AVV-01", "AVV-02", "RIC-01", "RIC-02"])
  })

  test("esito e colonna si combinano", () => {
    expect(ids({ esito: "difetto" })).toEqual(["AVV-02"])
    expect(ids({ esito: "fatte", colonna: "capo" })).toEqual(["RIC-01"])
    expect(ids({ esito: "fatte", colonna: "carlo" })).toEqual([
      "AVV-01",
      "AVV-02",
    ])
    expect(ids({ esito: "fatte" })).toEqual(["AVV-01", "AVV-02", "RIC-01"])
    expect(ids({ esito: "da_fare", colonna: "carlo" })).toEqual([
      "RIC-01",
      "RIC-02",
    ])
    expect(ids({ esito: "attesa" })).toEqual(["AVV-02"])
  })

  test("«esce dal PC»: INVIO, CANC, AI cloud e rete, non l'AI sul PC", () => {
    expect(ids({ esce: true })).toEqual(["AVV-02", "RIC-01"])
    expect(ids({ esce: true, esito: "difetto" })).toEqual(["AVV-02"])
  })

  test("cambiate dal giro precedente", () => {
    const before = [
      item("AVV-01", { elemento: "Avvia SearchJob", pagina: "Avvio" }),
    ]
    const changed = changedIds(items, before)
    expect([...changed].sort()).toEqual(["AVV-02", "RIC-01", "RIC-02"])
    expect(ids({ cambiate: true }, changed)).toEqual([
      "AVV-02",
      "RIC-01",
      "RIC-02",
    ])
    expect(changedIds(items, undefined).size).toBe(0)
  })

  test("ricerca su id, pagina, elemento, passi e note", () => {
    expect(ids({ q: "avv-02" })).toEqual(["AVV-02"])
    expect(ids({ q: "ricerca" })).toEqual(["RIC-01"])
    expect(ids({ q: "mappa" })).toEqual(["RIC-02"])
    expect(ids({ q: "PREMI stop" })).toEqual(["AVV-02"])
    expect(ids({ q: "resta vivo" })).toEqual(["AVV-02"])
    expect(ids({ q: "inesistente" })).toEqual([])
  })

  test("conta solo i filtri del menu", () => {
    expect(activeCount({ ...NO_FILTERS, q: "x" })).toBe(0)
    expect(activeCount({ ...NO_FILTERS, esito: "fatte", esce: true })).toBe(2)
  })
})

describe("righe e colonne", () => {
  test("ogni esito ha icona e parola, non solo colore", () => {
    const s = states(attempt("A", "carlo", "difetto"))
    const view = mount(
      <ItemRow
        item={item("A")}
        states={s}
        current={false}
        changed={false}
        onOpen={() => {}}
      />,
    )
    const text = view.container.textContent ?? ""
    expect(text).toContain("difetto")
    expect(text).toContain("da fare")
    expect(view.container.querySelectorAll("svg").length).toBe(2)
    view.unmount()
  })

  const panel = (own: boolean, a?: CollaudoAttempt) =>
    mount(
      <ColumnPanel
        column="carlo"
        attempt={a}
        giro={1}
        own={own}
        readOnly={false}
        waiting={false}
        onStart={() => {}}
        onOpenShot={() => {}}
      />,
    )

  test("la colonna dell'altro server è in sola lettura", () => {
    const view = panel(false, attempt("A", "carlo", "ok", { nota: "ok così" }))
    expect(view.container.textContent).toContain("ok così")
    expect(view.container.querySelector("button")).toBeNull()
    view.unmount()
  })

  test("la colonna di questo server ha «Inizia prova», poi «Riprova (dopo PR)»", () => {
    const first = panel(true)
    expect(first.container.textContent).toContain("Inizia prova")
    first.unmount()
    const again = panel(
      true,
      attempt("A", "carlo", "difetto", {
        difetto: { pr: 134, gravita: "grave" },
      }),
    )
    expect(again.container.textContent).toContain("Riprova (dopo PR #134)")
    again.unmount()
  })
})

function Holder({ seen }: { seen: { files: File[] } }) {
  return (
    <ShotPicker
      files={seen.files}
      onChange={(f) => {
        seen.files = f
      }}
    />
  )
}

describe("incolla", () => {
  const png = (name = "a.png") => new File(["x"], name, { type: "image/png" })
  const paste = (files: File[]) => {
    const ev = new Event("paste", { bubbles: true, cancelable: true })
    Object.defineProperty(ev, "clipboardData", {
      value: { files, getData: () => (files.length ? "" : "testo") },
    })
    act(() => {
      document.dispatchEvent(ev)
    })
    return ev
  }
  test("imagesOf prende solo i file immagine", () => {
    const text = new File(["x"], "a.txt", { type: "text/plain" })
    expect(
      imagesOf({ files: [png(), text] } as unknown as DataTransfer),
    ).toHaveLength(1)
    expect(imagesOf(null)).toEqual([])
  })

  test("oltre 10 MB serve un messaggio", () => {
    const big = png()
    Object.defineProperty(big, "size", { value: 11 * 1024 * 1024 })
    expect(checkShot(big)).toContain("10 MB")
    expect(checkShot(png())).toBeNull()
    // solo PNG, JPEG e WebP, con il nome del file scartato nel messaggio
    expect(checkShotFile(png())).toBeNull()
    const gif = new File(["x"], "a.gif", { type: "image/gif" })
    expect(checkShotFile(gif)).toContain("a.gif")
  })

  test("un'immagine incollata aggiunge l'anteprima, il testo si ignora", () => {
    const real = URL.createObjectURL
    URL.createObjectURL = () => "blob:finto"
    URL.revokeObjectURL = () => {}
    const seen = { files: [] as File[] }
    const view = mount(<Holder seen={seen} />)
    const text = paste([])
    expect(text.defaultPrevented).toBe(false)
    expect(seen.files).toHaveLength(0)
    const image = paste([png()])
    expect(image.defaultPrevented).toBe(true)
    expect(seen.files).toHaveLength(1)
    view.unmount()
    URL.createObjectURL = real
  })

  test("un'immagine enorme dà un messaggio e non entra", () => {
    const seen = { files: [] as File[] }
    const view = mount(<Holder seen={seen} />)
    const big = png("grande.png")
    Object.defineProperty(big, "size", { value: 11 * 1024 * 1024 })
    paste([big])
    expect(seen.files).toHaveLength(0)
    expect(view.container.querySelector("[role=alert]")?.textContent).toContain(
      "10 MB",
    )
    view.unmount()
  })
})

describe("finestra: stati vuoti", () => {
  let Window: typeof import("../../src/components/Collaudo/CollaudoWindow").default
  beforeAll(async () => {
    Window = (await import("../../src/components/Collaudo/CollaudoWindow"))
      .default
  })
  const flush = () =>
    act(async () => {
      await new Promise((r) => setTimeout(r, 0))
    })
  const wrap = (qc: QueryClient, node: ReactNode) => (
    <QueryClientProvider client={qc}>{node}</QueryClientProvider>
  )
  const qcWith = (entries: [unknown[], unknown][]) => {
    const qc = new QueryClient({
      defaultOptions: {
        queries: { staleTime: Number.POSITIVE_INFINITY, retry: false },
      },
    })
    for (const [key, value] of entries) qc.setQueryData(key, value)
    return qc
  }

  test("registro non disponibile: messaggio con il percorso", async () => {
    const qc = qcWith([
      [
        [K.collaudo, "config"],
        {
          colonna: "capo",
          registro_disponibile: false,
          registro: "C:/finto/registro",
          messaggio: "La cartella non esiste.",
        },
      ],
    ])
    const view = mount(wrap(qc, <Window />))
    await flush()
    const text = view.container.textContent ?? ""
    expect(text).toContain("Registro del collaudo non disponibile")
    expect(text).toContain("C:/finto/registro")
    view.unmount()
  })

  test("senza giri: «Apri il primo giro»", async () => {
    const stream = spyOn(CollaudoService, "collaudoStream").mockImplementation(
      (() =>
        Promise.resolve({
          stream: (async function* () {})(),
        })) as never,
    )
    const qc = qcWith([
      [
        [K.collaudo, "config"],
        {
          colonna: "capo",
          registro_disponibile: true,
          registro: "C:/finto/registro",
          messaggio: null,
        },
      ],
      [[K.collaudo, "giri"], []],
    ])
    const view = mount(wrap(qc, <Window />))
    await flush()
    expect(view.container.textContent).toContain("Apri il primo giro")
    expect(view.container.textContent).not.toContain("Registro del collaudo")
    view.unmount()
    stream.mockRestore()
  })
})

describe("grafica", () => {
  const dir = join(import.meta.dir, "../../src/components/Collaudo")
  test("nessun colore scritto nei componenti: stanno solo in tema.css", () => {
    const files = readdirSync(dir).filter((f) => f.endsWith(".tsx"))
    expect(files.length).toBeGreaterThan(5)
    for (const f of files) {
      const text = readFileSync(join(dir, f), "utf8")
      expect(text, f).not.toMatch(/#[0-9a-fA-F]{3,8}\b/)
      expect(text, f).not.toMatch(/rgba?\(/)
      expect(text, f).not.toMatch(/hsla?\(/)
    }
  })

  test("tema.css usa i token del prototipo sotto .collaudo, senza colori propri", () => {
    const css = readFileSync(join(dir, "tema.css"), "utf8")
    expect(css).not.toMatch(/#[0-9a-fA-F]{3,8}\b/)
    expect(css).not.toMatch(/rgba?\(/)
    const tokens = readFileSync(join(dir, "../../styles/tokens.css"), "utf8")
    for (const name of [
      "--bg",
      "--s1",
      "--s4",
      "--line2",
      "--tx",
      "--ok",
      "--er",
      "--wa",
      "--info",
    ]) {
      expect(tokens).toContain(`${name}:`) // il token esiste
      expect(css).toContain(`var(${name})`) // e la finestra lo usa
    }
    expect(css).toContain(".collaudo {")
    expect(tokens).toContain("Segoe UI")
    expect(tokens).toContain("Cascadia Mono")
  })
})
