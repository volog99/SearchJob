// Errore 104: una query che dipende da un testo ritardato (`useDebounced`) senza `keepPreviousData` svuota l'elenco
// a ogni tasto e smonta i figli, che perdono lo stato. Si controllano i sorgenti: ogni `useQuery` o
// `useInfiniteQuery` che usa il valore ritardato deve dichiarare `placeholderData: keepPreviousData`.
// Non vede un ritardo scritto a mano con un altro nome.
import { describe, expect, test } from "bun:test"
import { readdirSync, readFileSync } from "node:fs"
import { join } from "node:path"

const SRC = join(import.meta.dir, "../../src")

/** Il testo della chiamata che comincia alla parentesi in `from`. */
function call(source: string, from: number): string {
  let depth = 0
  for (let i = from; i < source.length; i++) {
    if (source[i] === "(") depth++
    if (source[i] === ")" && --depth === 0) return source.slice(from, i + 1)
  }
  return source.slice(from)
}

/** Righe delle query con un valore ritardato e senza `keepPreviousData`. */
function unstable(source: string): number[] {
  const delayed = [
    ...source.matchAll(/const (\w+) = (?:useDebounced|useDeferredValue)\(/g),
  ].map((m) => m[1])
  if (delayed.length === 0) return []
  const uses = new RegExp(`(?<![\\w.])(${delayed.join("|")})(?![\\w:])`)
  return [...source.matchAll(/\buse(?:Infinite)?Query\(/g)]
    .filter((m) => {
      const text = call(source, m.index + m[0].length - 1)
      return (
        uses.test(text) && !/placeholderData:\s*keepPreviousData/.test(text)
      )
    })
    .map((m) => source.slice(0, m.index).split("\n").length)
}

describe("ricerche ritardate (errore 104)", () => {
  test("ogni query con testo ritardato tiene i dati di prima", () => {
    const files = (readdirSync(SRC, { recursive: true }) as string[]).filter(
      (f) => f.endsWith(".tsx") || f.endsWith(".ts"),
    )
    let delayed = 0
    const bad = files.flatMap((name) => {
      const source = readFileSync(join(SRC, name), "utf8")
      if (/= useDebounced\(/.test(source)) delayed++
      return unstable(source).map((line) => `${name}:${line}`)
    })
    expect(delayed).toBeGreaterThan(2) // il controllo trova ancora i selettori
    expect(bad).toEqual([])
  })

  test("riconosce il selettore dell'errore originale", () => {
    const wrong = `const q = useDebounced(text)
const list = useQuery({ ...catalogQuery(type, q), enabled: open })`
    const right = `const q = useDebounced(text)
const list = useQuery({ ...catalogQuery(type, q), placeholderData: keepPreviousData })
const other = useQuery({ queryKey: ["profilo"], queryFn: read })`
    expect(unstable(wrong)).toEqual([2])
    expect(unstable(right)).toEqual([])
  })
})
