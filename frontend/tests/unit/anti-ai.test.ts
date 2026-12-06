// Controllo anti-«fatto dall'AI» (spec §7, piano T7.2): niente sfumature, vetro, ombre
// esagerate, emoji decorative, testi da modello. Gli stessi grep della verifica finale.
import { describe, expect, test } from "bun:test"
import { readdirSync, readFileSync, statSync } from "node:fs"
import { join } from "node:path"

const SRC = join(import.meta.dir, "../../src")

function* files(dir: string): Generator<string> {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name)
    if (statSync(path).isDirectory()) {
      if (name !== "client") yield* files(path) // il client generato non si tocca
    } else if (/\.(tsx?|css)$/.test(name)) yield path
  }
}

const hits = (re: RegExp, filter = (_p: string) => true) => {
  const out: string[] = []
  for (const path of files(SRC)) {
    if (!filter(path)) continue
    const text = readFileSync(path, "utf8")
    text.split("\n").forEach((line, i) => {
      if (re.test(line)) out.push(`${path.slice(SRC.length + 1)}:${i + 1}`)
    })
  }
  return out
}

describe("anti-AI", () => {
  test("nessuna sfumatura nei componenti (solo lo scorrimento dello skeleton in CSS)", () => {
    expect(hits(/gradient/, (p) => !p.endsWith(".css"))).toEqual([])
    // l'unica sfumatura è nell'utility animate-shimmer di index.css: si cerca per contenuto, non per riga
    const css = readFileSync(join(SRC, "index.css"), "utf8")
    const riga = css.slice(0, css.indexOf("gradient")).split("\n").length
    expect(hits(/gradient/, (p) => p.endsWith(".css"))).toEqual([
      `index.css:${riga}`,
    ])
    expect(css.indexOf("gradient")).toBeGreaterThan(
      css.indexOf("@utility animate-shimmer"),
    )
  })
  test("niente vetro, ombre arbitrarie o esagerate", () => {
    expect(hits(/backdrop-blur|\bblur-/)).toEqual([])
    expect(hits(/shadow-\[/)).toEqual([])
    expect(hits(/shadow-(xl|2xl)\b/)).toEqual([])
  })
  test("niente emoji decorative né scintille", () => {
    expect(hits(/[\u{1F300}-\u{1FAFF}\u{2728}\u{2B50}]/u)).toEqual([])
  })
  test("niente testi da modello", () => {
    expect(hits(/Nessun dato\s*[<."']/)).toEqual([])
    expect(hits(/Inserisci qui/)).toEqual([])
    expect(hits(/Benvenut/)).toEqual([])
    expect(hits(/[>"'`]\s*(Unlock|Elevate|Seamless)\b/)).toEqual([])
    expect(hits(/potenziat[oa] dall|nel futuro/)).toEqual([])
  })
})
