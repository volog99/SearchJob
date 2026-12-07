// F6–F9: errori sempre visibili, motivo vero, scaricamenti senza doppioni, pulsanti bloccati durante l'invio.
import { describe, expect, test } from "bun:test"
import { readdirSync, readFileSync, statSync } from "node:fs"
import { join } from "node:path"
import { AxiosError, AxiosHeaders } from "axios"

import { onMutationError } from "../../src/lib/apiErrors"
import { runDownload } from "../../src/lib/download"
import { markErrorShown, recentNotice } from "../../src/lib/notices"

const SRC = join(import.meta.dir, "../../src")
const files = (dir: string): string[] =>
  readdirSync(dir).flatMap((n) => {
    const p = join(dir, n)
    if (statSync(p).isDirectory()) return n === "client" ? [] : files(p)
    return /\.tsx?$/.test(n) ? [p] : []
  })
const sources = files(SRC).map(
  // su Windows i percorsi hanno `\`: si confrontano sempre con `/`
  (f) =>
    [
      f.replace(SRC, "").replaceAll("\\", "/"),
      readFileSync(f, "utf8"),
    ] as const,
)

const serverError = () =>
  new AxiosError("Request failed", "ERR_BAD_RESPONSE", undefined, undefined, {
    status: 500,
    statusText: "",
    headers: {},
    config: { headers: new AxiosHeaders() },
    data: { detail: "Errore interno" },
  })

describe("errori delle azioni", () => {
  test("F6: un 500 su un'azione senza gestione propria mostra un avviso", () => {
    markErrorShown(0, null)
    const mutation = { options: {}, meta: undefined } as never
    onMutationError(serverError(), undefined, undefined, mutation)
    expect(recentNotice()?.description).toBeTruthy()
  })

  test("F7: nessun componente legge `body.detail` a mano (si usa errorText)", () => {
    const bad = sources
      .filter(([f]) => !f.endsWith("lib/errorText.ts"))
      .filter(([, t]) => t.includes("body?: { detail"))
      .map(([f]) => f)
    expect(bad).toEqual([])
  })
})

describe("scaricamenti (F8)", () => {
  test("doppio clic: un solo scaricamento", async () => {
    let calls = 0
    let release = () => {}
    const slow = () =>
      new Promise<void>((r) => {
        calls++
        release = r
      })
    const first = runDownload("prova", slow)
    const second = await runDownload("prova", slow)
    release()
    expect(await first).toBe(true)
    expect(second).toBe(false)
    expect(calls).toBe(1)
  })

  test("errore: nessuna eccezione, avviso mostrato", async () => {
    markErrorShown(0, null)
    const ok = await runDownload("rotto", async () => {
      throw serverError()
    })
    expect(ok).toBe(false)
    expect(recentNotice()?.description).toBe("Errore interno")
  })

  test("gli scaricamenti passano tutti dall'helper", () => {
    const bad = sources
      .filter(([f]) => !f.endsWith("lib/download.ts"))
      .filter(
        ([, t]) => /responseType: "blob"/.test(t) && !t.includes("runDownload"),
      )
      .filter(([f]) => !f.endsWith("DocumentPreview.tsx")) // anteprima nella pagina, non uno scaricamento
      .filter(([f]) => !f.endsWith("DocumentReading.tsx")) // pagina della lettura animata, non uno scaricamento
      .filter(([f]) => !f.endsWith("Collaudo/ShotViewer.tsx")) // miniature e vista grande, non uno scaricamento
      .filter(([f]) => !f.endsWith("Jobs/Concorsi.tsx")) // errore sulla riga del concorso, bottone spento in corso
      .map(([f]) => f)
    expect(bad).toEqual([])
  })
})

// fine del tag di apertura: il primo «>» fuori dalle graffe (le frecce `=>` stanno dentro)
function tagEnd(t: string, s: number) {
  let depth = 0
  for (let i = s; i < t.length; i++) {
    if (t[i] === "{") depth++
    else if (t[i] === "}") depth--
    else if (t[i] === ">" && depth === 0) return i
  }
  return t.length
}

test("F9: ogni pulsante che invia un'azione è bloccato durante l'invio", () => {
  const bad: string[] = []
  for (const [f, t] of sources) {
    for (const m of t.matchAll(/on(Click|Select)=\{\(\) => \w+\.mutate\(/g)) {
      let s = t.lastIndexOf("<", m.index)
      while (s > 0 && !/<[A-Za-z]/.test(t.slice(s, s + 2)))
        s = t.lastIndexOf("<", s - 1)
      if (!t.slice(s, tagEnd(t, s)).includes("disabled"))
        bad.push(`${f}:${t.slice(0, m.index).split("\n").length}`)
    }
  }
  expect(bad).toEqual([])
})
