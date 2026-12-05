// Sistema grafico (spec ridisegno variante F §2): contrasti, nomi unici, alias, tinte.
import { describe, expect, test } from "bun:test"
import { existsSync, readFileSync } from "node:fs"
import { join } from "node:path"
import { misura, readTokens } from "../../../scripts/design/contrasti.mjs"
import { TINTS, tintFor } from "../../src/styles/tints"

const SRC = join(import.meta.dir, "../../src")
const tokensCss = readFileSync(join(SRC, "styles/tokens.css"), "utf8")
const indexCss = readFileSync(join(SRC, "index.css"), "utf8")
const nomi = (css: string) =>
  [...css.matchAll(/^\s*--([\w-]+):/gm)].map((m) => m[1])

describe("contrasti sulle coppie della tabella §2.2", () => {
  const tokens = readTokens(tokensCss)
  const { missing, rows } = misura(tokens)
  test("nessun token mancante", () => expect(missing).toEqual([]))
  for (const r of rows)
    test(`${r.label} >= ${r.min}`, () =>
      expect(r.r).toBeGreaterThanOrEqual(r.min))
  test("testo terzo almeno 7:1, bordo dei campi almeno 3:1", () => {
    const riga = (etichetta: string) => {
      const x = rows.find((y) => y.label === etichetta)
      if (!x) throw new Error(`coppia assente: ${etichetta}`)
      return x
    }
    for (const s of ["bg", "s1", "s2", "s3", "s4"]) {
      const r = riga(`Testo terzo su ${s}`)
      expect(r.min).toBe(7)
      expect(r.r).toBeGreaterThanOrEqual(7)
    }
    expect(riga("Bordo dei campi su riquadro").r).toBeGreaterThanOrEqual(3)
  })
  test("un token mancante è rosso", () => {
    const { tx: _, ...senza } = tokens
    expect(misura(senza).missing).toContain("tx")
  })
  test("la conversione OKLCH dà l'esadecimale del prototipo (±1 per canale: i valori sono arrotondati)", () => {
    const canali = (h: string) =>
      [1, 3, 5].map((i) => Number.parseInt(h.slice(i, i + 2), 16))
    const vicino = (a: string, b: string) =>
      canali(a).every((v, i) => Math.abs(v - canali(b)[i]) <= 1)
    expect(vicino(tokens.bg, "#141518")).toBe(true)
    expect(vicino(tokens.acc, "#F67E42")).toBe(true)
    expect(vicino(tokens.tx, "#EFF0F3")).toBe(true)
    expect(vicino(tokens.bg, "#EFF0F3")).toBe(false)
  })
})

describe("nomi dei token", () => {
  test("nessun nome definito due volte in tokens.css", () => {
    const n = nomi(tokensCss)
    expect(n.filter((x, i) => n.indexOf(x) !== i)).toEqual([])
  })
  test("tema.css del Collaudo (se c'è) non ridefinisce i token", () => {
    const tema = join(SRC, "components/Collaudo/tema.css")
    if (!existsSync(tema)) return // la finestra non è ancora su main: il collegamento si fa in R10
    const propri = new Set(nomi(tokensCss))
    expect(
      nomi(readFileSync(tema, "utf8")).filter((x) => propri.has(x)),
    ).toEqual([])
  })
  test("index.css: ogni alias punta a un token esistente e non scrive colori", () => {
    const propri = new Set(nomi(tokensCss))
    const alias = [
      ...indexCss
        .slice(0, indexCss.indexOf("@theme inline"))
        .matchAll(/^\s*--([\w-]+):\s*var\(--([\w-]+)\)/gm),
    ]
    expect(alias.length).toBeGreaterThan(40)
    const nomiIndex = new Set(nomi(indexCss))
    for (const [, nome, verso] of alias)
      expect(
        propri.has(verso) || nomiIndex.has(verso),
        `${nome} -> ${verso}`,
      ).toBe(true)
    expect(/#[0-9a-f]{3,8}\b|oklch\(|rgba?\(/i.test(indexCss)).toBe(false)
  })
  test("scala di 7 misure e profilo vuoto di caratteri: ripiego presente", () => {
    expect(nomi(tokensCss).filter((x) => x.startsWith("t-")).length).toBe(7)
    expect(tokensCss).toContain("font-display: block")
    expect(tokensCss).toContain("size-adjust")
  })
})

describe("tinte per significato", () => {
  test("solo le tre classi del prototipo", () => {
    expect(new Set(Object.values(TINTS))).toEqual(
      new Set(["f-ice", "f-sage", "f-sand"]),
    )
  })
  test("titolo noto → tinta; titolo sconosciuto o vuoto → grafite neutra", () => {
    expect(tintFor("Soglia di affinità")).toBe("f-sage")
    expect(tintFor("Fonti")).toBe("f-sand")
    expect(tintFor("Solleciti e scadenze")).toBe("f-ice")
    expect(tintFor("")).toBe("")
    expect(tintFor("Qualunque altro riquadro")).toBe("")
  })
  test("ogni tinta ha i suoi tre token in tokens.css e la sua classe in index.css", () => {
    for (const k of ["ice", "sage", "sand"]) {
      for (const s of ["b", "l", "h"])
        expect(nomi(tokensCss)).toContain(`${k}-${s}`)
      expect(indexCss).toContain(`.f-${k} {`)
    }
  })
})
