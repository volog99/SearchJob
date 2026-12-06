// Regola «niente colori scritti» (spec ridisegno variante F §2.5): rosso e verde per ogni tipo di colore.
import { afterAll, describe, expect, test } from "bun:test"
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { dirname, join } from "node:path"
import { nuove, scan } from "../../../scripts/design/colori.mjs"

const dirs: string[] = []
afterAll(() => {
  for (const d of dirs) rmSync(d, { recursive: true, force: true })
})

function prova(file: string, contenuto: string) {
  const dir = mkdtempSync(join(tmpdir(), "colori-"))
  dirs.push(dir)
  const p = join(dir, file)
  mkdirSync(dirname(p), { recursive: true })
  writeFileSync(p, contenuto)
  return scan(dir) as {
    violations: { regola: string }[]
    exceptions: { motivo: string }[]
  }
}
const regole = (file: string, c: string) =>
  prova(file, c).violations.map((v) => v.regola)

describe("colori.mjs", () => {
  test("esadecimale: rosso", () => {
    expect(regole("a.tsx", 'const c = "#F67E42"')).toEqual(["esadecimale"])
    expect(regole("a.css", ".x{color:#fff}")).toEqual(["esadecimale"])
  })
  test("funzioni colore: rosso", () => {
    for (const f of [
      "rgb(1 2 3)",
      "rgba(0,0,0,.1)",
      "hsl(1 2% 3%)",
      "oklch(50% 0.1 20)",
      "color-mix(in oklch, red, blue)",
    ])
      expect(regole("a.css", `.x{color:${f}}`)).toEqual(["funzione colore"])
  })
  test("classi di tavolozza: rosso", () => {
    for (const c of [
      "text-red-500",
      "border-zinc-700",
      "hover:bg-blue-600",
      "bg-[#123456]",
      "bg-white",
      "text-black",
    ])
      expect(regole("a.tsx", `<p className="${c}" />`)).not.toEqual([])
  })
  test("falsi positivi: verde", () => {
    const ok = [
      '<a href="#contenuto-principale">Vai</a>',
      '<p className="text-foreground bg-card border-border text-muted-foreground" />',
      'const x = "&#8212;"',
      "color: var(--tx); background: var(--s2);",
      '<p className="whitespace-nowrap bg-primary text-primary-foreground" />',
      'id="#main"',
    ]
    for (const c of ok) expect(regole("a.tsx", c)).toEqual([])
  })
  test("--acc solo nei componenti scala", () => {
    expect(regole("components/Tabella.tsx", "color: var(--acc)")).toEqual([
      "arancio fuori dalle scale",
    ])
    expect(
      regole("components/Vote/Quadrant.tsx", "stroke: var(--acc)"),
    ).toEqual([])
    expect(
      regole("components/Home/DayClock.tsx", "fill: var(--acc-h)"),
    ).toEqual([])
  })
  test("colori-ok: eccezione contata, non violazione", () => {
    const r = prova(
      "a.tsx",
      'const carta = "#ffffff" // colori-ok: anteprima su foglio bianco',
    )
    expect(r.violations).toEqual([])
    expect(r.exceptions.map((e) => e.motivo)).toEqual([
      "anteprima su foglio bianco",
    ])
  })
  test("tokens.css, vendor e client sono esclusi", () => {
    expect(
      regole("styles/tokens.css", ":root{--a:#fff;--b:oklch(1 0 0)}"),
    ).toEqual([])
    expect(regole("vendor/leaflet/l.css", "a{color:#fff}")).toEqual([])
    expect(regole("client/x.ts", 'const a = "#fff"')).toEqual([])
  })
  test("--conta: una voce nuova fallisce anche se il numero non cresce", () => {
    const v = (file: string, regola: string) => ({
      file,
      line: 1,
      regola,
      testo: "",
    })
    const base = ["a.tsx:esadecimale", "b.tsx:funzione colore"]
    expect(nuove([v("a.tsx", "esadecimale")], base)).toEqual([])
    expect(nuove([v("c.tsx", "esadecimale")], base).map((x) => x.file)).toEqual(
      ["c.tsx"],
    )
  })
})
