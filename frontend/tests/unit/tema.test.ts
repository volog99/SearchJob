// Fondamenta grafiche: alias dei token (variante F, R1), caratteri nel bundle, catalogo delle animazioni con
// «riduci movimento», nessun tema chiaro. I contrasti sono in token-grafici.test.ts.
import { describe, expect, test } from "bun:test"
import { readdirSync, readFileSync, statSync } from "node:fs"
import { join } from "node:path"

const ROOT = join(import.meta.dir, "../..")
const css = readFileSync(join(ROOT, "src/index.css"), "utf8")
const main = readFileSync(join(ROOT, "src/main.tsx"), "utf8")
const tokens = readFileSync(join(ROOT, "src/styles/tokens.css"), "utf8")
const html = readFileSync(join(ROOT, "index.html"), "utf8")

const token = (name: string) =>
  css.match(new RegExp(`--${name}:\\s*([^;]+);`))?.[1].trim()

function* sources(dir: string): Generator<string> {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name)
    if (statSync(path).isDirectory()) yield* sources(path)
    else if (/\.(tsx?|css)$/.test(name)) yield path
  }
}
const SRC = [...sources(join(ROOT, "src"))]

describe("token della variante F (alias in index.css, valori in styles/tokens.css)", () => {
  test.each([
    ["primary", "var(--tx)"],
    ["primary-foreground", "var(--bg)"],
    ["background", "var(--bg)"],
    ["card", "var(--s2)"],
    ["surface-2", "var(--s3)"],
    ["surface-3", "var(--s4)"],
    ["border", "var(--edge)"],
    ["border-strong", "var(--field)"],
    ["foreground", "var(--tx)"],
    ["foreground-secondary", "var(--tx2)"],
    ["ring", "var(--tx)"],
    ["ai", "var(--info)"],
    ["radius-chip", "var(--r-chip)"],
    ["radius-control", "var(--r-ctl)"],
    ["radius-card", "var(--r-box)"],
  ])("--%s è alias di %s", (name, value) => {
    expect(token(name)).toBe(value)
  })

  test("i raggi di Tailwind seguono i ruoli (chip, controllo, scheda)", () => {
    expect(token("radius-sm")).toBe("var(--radius-chip)")
    expect(token("radius-md")).toBe("var(--radius-control)")
    expect(token("radius-lg")).toBe("var(--radius-card)")
  })

  test("caratteri Inter e Geist Mono come font-sans e font-mono", () => {
    expect(token("font-sans")).toBe("var(--sans)")
    expect(token("font-mono")).toBe("var(--mono)")
    expect(tokens).toMatch(/--sans:\s*"Inter"/)
    expect(tokens).toMatch(/--mono:\s*"Geist Mono"/)
  })
})

describe("animazioni", () => {
  test.each([
    "fade-in",
    "rise",
    "list-in",
    "bar-fill",
    "check-pop",
    "shimmer",
    "global-bar",
    "pulse-dot",
    "drawer",
  ])("@keyframes %s", (name) => {
    expect(css).toMatch(new RegExp(`@keyframes ${name}\\s*\\{`))
  })

  test("con «riduci movimento» tutto a 0,01 ms e scorrimento immediato", () => {
    const block = css.match(
      /@media \(prefers-reduced-motion: reduce\)\s*\{([\s\S]*?)\n\}/,
    )?.[1]
    expect(block).toBeDefined()
    expect(block).toContain("animation-duration: 0.01ms !important")
    expect(block).toContain("transition-duration: 0.01ms !important")
    expect(block).toContain("scroll-behavior: auto !important")
  })
})

describe("solo tema scuro", () => {
  test("nessun blocco .dark né variante dark in index.css", () => {
    expect(css).not.toMatch(/\.dark\s*\{/)
    expect(css).not.toContain("@custom-variant dark")
    expect(css).toContain("color-scheme: dark")
  })

  test("nessun prefisso dark: e nessun ThemeProvider nei sorgenti", () => {
    const found = SRC.filter((f) => {
      const text = readFileSync(f, "utf8")
      return (
        /\bdark:\S/.test(text) ||
        /useTheme|next-themes|theme-provider/.test(text)
      )
    }).map((f) => f.slice(ROOT.length))
    expect(found).toEqual([])
  })

  test("index.html dichiara color-scheme dark", () => {
    expect(html).toContain('<meta name="color-scheme" content="dark" />')
  })
})

describe("caratteri nel bundle", () => {
  test("i caratteri stanno in src/assets/fonts e li carica tokens.css, non fontsource", () => {
    expect(main).not.toContain("@fontsource")
    expect(tokens).toContain("../assets/fonts/InterVariable-latin.woff2")
    expect(tokens).toContain("../assets/fonts/GeistMono-latin.woff2")
    expect(tokens).toContain("font-display: block")
  })

  test("nessun carattere o script da CDN", () => {
    const cdn = /fonts\.googleapis|fonts\.gstatic|cdnjs|jsdelivr|unpkg/
    expect(cdn.test(html)).toBe(false)
    expect(SRC.filter((f) => cdn.test(readFileSync(f, "utf8")))).toEqual([])
  })
})
