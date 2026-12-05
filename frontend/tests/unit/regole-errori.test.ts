// Regole del registro degli errori (docs/ottimizzazione/errori.md) controllate sul sorgente dell'interfaccia: il
// numero nel nome del test è quello della regola. Limite: si leggono i testi, non i tipi (forme insolite sfuggono).
import { describe, expect, test } from "bun:test"
import { readdirSync, readFileSync, statSync } from "node:fs"
import { join } from "node:path"

const SRC = join(import.meta.dir, "../../src")
const files = (dir: string): string[] =>
  readdirSync(dir).flatMap((n) => {
    const p = join(dir, n)
    if (statSync(p).isDirectory()) return n === "client" ? [] : files(p)
    return /\.tsx?$/.test(n) ? [p] : []
  })
// su Windows i percorsi hanno `\`: si confrontano sempre con `/`
const sources = files(SRC).map(
  (f) =>
    [
      f.replace(SRC, "").replaceAll("\\", "/"),
      readFileSync(f, "utf8"),
    ] as const,
)

/** Testo dall'indice `start` fino alla virgola o alla parentesi che chiude il valore (parentesi bilanciate). */
const valueAt = (text: string, start: number, comma = true): string => {
  let depth = 0
  for (let i = start; i < text.length; i++) {
    const c = text[i]
    if ("([{".includes(c)) depth++
    else if (")]}".includes(c)) {
      if (depth === 0) return text.slice(start, i)
      depth--
    } else if (comma && c === "," && depth === 0) return text.slice(start, i)
  }
  return text.slice(start)
}

const CLOSES =
  /set\w*Open\w*\(\s*false\s*\)|\bonClose\(|onOpenChange\(\s*false|\breset\(|\bclose\(\)/

/** Regola 103: un `onSettled` che chiude il modulo o lo azzera (lo fa anche quando il salvataggio fallisce). */
const closingOnSettled = (text: string): string[] =>
  [...text.matchAll(/\bonSettled\s*:/g)]
    .map((m) => valueAt(text, (m.index ?? 0) + m[0].length))
    .filter((body) => CLOSES.test(body))

/** Regola 524: `queryFn: () => XService.y(…)` senza `.then((r) => r.data)`: la query riceve la risposta intera. */
const queryFnWithoutData = (text: string): string[] =>
  [...text.matchAll(/queryFn:\s*(?:async\s*)?\(\)\s*=>\s*(\w+Service\.\w+)\(/g)]
    .filter((m) => {
      const open = (m.index ?? 0) + m[0].length
      const call = valueAt(text, open, false)
      return !/^\)\s*\.then\(/.test(text.slice(open + call.length))
    })
    .map((m) => m[1])

describe("regole degli errori sul sorgente", () => {
  test("i controlli riconoscono i casi", () => {
    expect(
      closingOnSettled(
        "useMutation({ onSettled: () => { setIsOpen(false); qc.invalidateQueries() }, })",
      ),
    ).toHaveLength(1)
    expect(
      closingOnSettled("{ onSettled: () => reset(), onError: x }"),
    ).toHaveLength(1)
    expect(
      closingOnSettled(
        "{ onSuccess: () => setOpen(false), onSettled: () => qc.invalidateQueries({ queryKey: k }) }",
      ),
    ).toHaveLength(0)
    expect(
      queryFnWithoutData("queryFn: () => McpService.mcpConfig(),"),
    ).toEqual(["McpService.mcpConfig"])
    expect(
      queryFnWithoutData(
        "queryFn: () =>\n  CvService.listCv({ path: { id } }, opts).then((r) => r.data),",
      ),
    ).toHaveLength(0)
  })

  test("94: le pagine di _layout non restituiscono null (PageLoading, NoProfile)", () => {
    const pages = sources.filter(([p]) => p.startsWith("/routes/_layout/"))
    expect(pages.length).toBeGreaterThan(10)
    expect(
      pages.filter(([, t]) => /\breturn null\b/.test(t)).map(([p]) => p),
    ).toEqual([])
  })

  test("103: onSettled non chiude né azzera un modulo (si chiude in onSuccess)", () => {
    expect(
      sources.filter(([, t]) => closingOnSettled(t).length).map(([p]) => p),
    ).toEqual([])
  })

  test("524: ogni queryFn su un servizio del client finisce con .then((r) => r.data)", () => {
    expect(sources.some(([, t]) => /queryFn:[^\n]*Service\./.test(t))).toBe(
      true,
    )
    expect(
      sources.flatMap(([p, t]) =>
        queryFnWithoutData(t).map((c) => `${p}: ${c}`),
      ),
    ).toEqual([])
  })
})
