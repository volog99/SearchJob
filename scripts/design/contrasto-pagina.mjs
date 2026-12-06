// Contrasto reale dei testi di una pagina: per ogni elemento con testo prende il colore calcolato dal browser (con
// trasparenza e opacità) e lo sfondo effettivo (strati sovrapposti), poi misura il rapporto WCAG 2.1.
// Serve per i testi spenti «a occhio al limite» (critico di R2): etichette di gruppo a 12 px, «Annullata», sottotitoli.
// Uso: node scripts/design/contrasto-pagina.mjs [--web=http://localhost:5174] [--only=/,/componenti] [--min=4.5]
// Stampa i testi sotto il minimo (4,5 sotto i 18 px, 3 da 24 px o da 19 px in grassetto) e esce con 1 se ce ne sono.
import { createRequire } from "node:module"
import path from "node:path"
import { fileURLToPath } from "node:url"

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..")
const require = createRequire(path.join(REPO, "frontend", "package.json"))
const { chromium } = require("playwright")
const args = Object.fromEntries(
  process.argv.slice(2).map((a) => a.replace(/^--/, "").split("=")),
)
const say = (s) => process.stdout.write(`${s}\n`)
const WEB = args.web ?? "http://localhost:5174"
const ROUTES = (args.only ?? "/").split(",")

/** Eseguito nel browser: elenco dei testi con colore e sfondo effettivi. */
function misura() {
  const over = (top, under) => {
    const a = top[3]
    return [0, 1, 2].map((i) => top[i] * a + under[i] * (1 - a)).concat(1)
  }
  const canvas = document
    .createElement("canvas")
    .getContext("2d", { willReadFrequently: true })
  // qualunque sintassi (oklch, color-mix…) → un pixel → rgba
  const norm = (css) => {
    canvas.clearRect(0, 0, 1, 1)
    canvas.fillStyle = css
    canvas.fillRect(0, 0, 1, 1)
    const [r, g, b, a] = canvas.getImageData(0, 0, 1, 1).data
    return [r, g, b, a / 255]
  }
  const bgOf = (el) => {
    const layers = []
    for (let n = el; n; n = n.parentElement) {
      const c = norm(getComputedStyle(n).backgroundColor)
      if (c && c[3] > 0) layers.push(c)
      if (c && c[3] === 1) break
    }
    return layers
      .reverse()
      .reduce((under, top) => over(top, under), [20, 21, 24, 1])
  }
  const lum = ([r, g, b]) => {
    const f = (v) => {
      const c = v / 255
      return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
    }
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
  }
  const out = []
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
  const seen = new Set()
  for (let t = walker.nextNode(); t; t = walker.nextNode()) {
    const el = t.parentElement
    const text = t.textContent.trim()
    if (
      !text ||
      !el ||
      seen.has(el) ||
      ["SCRIPT", "STYLE", "NOSCRIPT"].includes(el.tagName)
    )
      continue
    const st = getComputedStyle(el)
    const box = el.getBoundingClientRect()
    if (
      st.visibility === "hidden" ||
      st.display === "none" ||
      box.width === 0 ||
      box.height === 0
    )
      continue
    if (el.closest("[disabled],[aria-disabled=true]")) continue // i testi spenti dei pulsanti disattivati sono esentati
    seen.add(el)
    let opacity = 1
    for (let n = el; n; n = n.parentElement)
      opacity *= +getComputedStyle(n).opacity
    const bg = bgOf(el)
    const fgRaw = norm(st.color)
    if (!fgRaw) continue
    const fg = over([fgRaw[0], fgRaw[1], fgRaw[2], fgRaw[3] * opacity], bg)
    const [h, l] = [lum(fg), lum(bg)].sort((x, y) => y - x)
    const size = parseFloat(st.fontSize)
    const bold = +st.fontWeight >= 700
    out.push({
      ratio: (h + 0.05) / (l + 0.05),
      size,
      need: size >= 24 || (size >= 18.66 && bold) ? 3 : 4.5,
      text: text.slice(0, 40),
      tag: `${el.tagName.toLowerCase()}${el.className && typeof el.className === "string" ? `.${el.className.split(" ")[0]}` : ""}`,
    })
  }
  return out
}

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1366, height: 768 } })
let bad = 0
for (const route of ROUTES) {
  await page.goto(WEB + route)
  await page.waitForLoadState("networkidle").catch(() => {})
  await page.waitForTimeout(800)
  if (args.click) {
    // popover e finestre: prima di misurare preme il pulsante con questo nome
    await page.getByRole("button", { name: args.click }).first().click()
    await page.waitForTimeout(600)
  }
  const rows = await page.evaluate(misura)
  const low = rows
    .filter((r) => r.ratio < r.need)
    .sort((a, b) => a.ratio - b.ratio)
  say(
    `${route}: ${rows.length} testi, ${low.length} sotto il minimo, più basso ${Math.min(...rows.map((r) => r.ratio)).toFixed(2)}`,
  )
  for (const r of low.slice(0, 25))
    say(
      `  ${r.ratio.toFixed(2)} (serve ${r.need}) ${r.size}px ${r.tag} «${r.text}»`,
    )
  bad += low.length
}
await browser.close()
process.exit(bad ? 1 : 0)
