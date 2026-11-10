// Fondamenta della direzione A «Grafite e ambra» (spec 2026-11-10 §2, §5, §9.2): token, caratteri nel bundle,
// catalogo delle animazioni con «riduci movimento», nessun tema chiaro.
import { describe, expect, test } from "bun:test"
import { readdirSync, readFileSync, statSync } from "node:fs"
import { join } from "node:path"

const ROOT = join(import.meta.dir, "../..")
const css = readFileSync(join(ROOT, "src/index.css"), "utf8")
const main = readFileSync(join(ROOT, "src/main.tsx"), "utf8")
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

describe("token della direzione A", () => {
  test.each([
    ["primary", "#E9A83B"],
    ["ai", "#5CC9BE"],
    ["background", "#141311"],
    ["card", "#1B1A17"],
    ["surface-2", "#222120"],
    ["surface-3", "#2A2927"],
    ["border-strong", "#6B675E"],
    ["foreground-secondary", "#B8B2A6"],
    ["radius-chip", "4px"],
    ["radius-control", "6px"],
    ["radius-card", "10px"],
  ])("--%s vale %s", (name, value) => {
    expect(token(name)?.toUpperCase()).toBe(value.toUpperCase())
  })

  test("i raggi di Tailwind seguono i ruoli (chip, controllo, scheda)", () => {
    expect(token("radius-sm")).toBe("var(--radius-chip)")
    expect(token("radius-md")).toBe("var(--radius-control)")
    expect(token("radius-lg")).toBe("var(--radius-card)")
  })

  test("caratteri Plex come font-sans e font-mono", () => {
    expect(token("font-sans")).toMatch(/^"IBM Plex Sans Variable"/)
    expect(token("font-mono")).toMatch(/^"IBM Plex Mono"/)
  })
})

describe("contrasti (WCAG 2.1)", () => {
  const lum = (hex: string) => {
    const [r, g, b] = [1, 3, 5]
      .map((i) => Number.parseInt(hex.slice(i, i + 2), 16) / 255)
      .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b
  }
  const ratio = (a: string, b: string) => {
    const [h, l] = [lum(a), lum(b)].sort((x, y) => y - x)
    return (h + 0.05) / (l + 0.05)
  }
  const hex = (name: string) => {
    const v = token(name)
    expect(v).toMatch(/^#[0-9A-Fa-f]{6}$/)
    return v as string
  }
  test.each([
    ["foreground", "background", 12],
    ["foreground", "surface-3", 12],
    ["foreground-secondary", "background", 7],
    ["foreground-secondary", "surface-3", 4.5],
    ["muted-foreground", "surface-2", 4.5],
    ["primary", "surface-2", 4.5],
    ["primary-foreground", "primary", 4.5],
    ["primary-foreground", "primary-hover", 4.5],
    ["primary", "primary-soft", 3],
    ["foreground", "secondary", 4.5],
    ["ai", "ai-soft", 3],
    ["success", "success-soft", 3],
    ["warning", "warning-soft", 3],
    ["destructive", "destructive-soft", 3],
    ["info", "info-soft", 3],
    ["border-strong", "card", 3],
  ])("%s su %s ≥ %s:1", (fg, bg, min) => {
    expect(ratio(hex(fg), hex(bg))).toBeGreaterThanOrEqual(min)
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
  test("main.tsx importa Plex Sans (variabile) e Plex Mono da fontsource", () => {
    expect(main).toContain('import "@fontsource-variable/ibm-plex-sans"')
    expect(main).toMatch(/import "@fontsource\/ibm-plex-mono/)
  })

  test("nessun carattere o script da CDN", () => {
    const cdn = /fonts\.googleapis|fonts\.gstatic|cdnjs|jsdelivr|unpkg/
    expect(cdn.test(html)).toBe(false)
    expect(SRC.filter((f) => cdn.test(readFileSync(f, "utf8")))).toEqual([])
  })
})
