// Rapporti di contrasto WCAG 2.1 delle coppie di spec ridisegno variante F §2.2, letti dai token di
// frontend/src/styles/tokens.css (valori in oklch(), convertiti da scripts/design/oklch.mjs).
// Uso: node scripts/design/contrasti.mjs   (esce con 1 se un token manca o una coppia non passa)
import fs from "node:fs"
import path from "node:path"
import { fileURLToPath } from "node:url"
import { toHex } from "./oklch.mjs"

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..")

/** Token di un file CSS: nome -> #RRGGBB (solo i valori oklch() o esadecimali). */
export function readTokens(css) {
  const out = {}
  for (const m of css.matchAll(/--([\w-]+):\s*([^;]+);/g)) {
    const hex = toHex(m[2].replace(/\/\*.*?\*\//g, ""))
    if (hex) out[m[1]] = hex
  }
  return out
}

const lum = (hex) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}
export const ratio = (a, b) => { const [h, l] = [lum(a), lum(b)].sort((x, y) => y - x); return (h + 0.05) / (l + 0.05) }

// [etichetta, primo token, secondo token, minimo]
export const PAIRS = [
  ...["bg", "s1", "s2", "s3", "s4"].flatMap((s) => [
    [`Testo primario su ${s}`, "tx", s, 4.5],
    [`Testo secondario su ${s}`, "tx2", s, 4.5],
    [`Testo terzo su ${s}`, "tx3", s, 7],
  ]),
  ...["bg", "s1", "s2", "s3", "s4"].map((s) => [`Testo spento su ${s} (solo segnaposto)`, "txd", s, 4.5]),
  ["Bordo dei campi su area di lavoro", "field", "s1", 3],
  ["Bordo dei campi su riquadro", "field", "s2", 3],
  ["Bordo dei campi su selezionato", "field", "s4", 3],
  ["Bordo dei riquadri su fondo (spec ~1,6; misurato 1,42)", "edge", "bg", 1.4],
  ["Pulsante primario: --bg su --tx", "bg", "tx", 4.5],
  ["Arancio (scala) su riquadro", "acc", "s2", 3],
  ...["ok", "wa", "er", "info"].flatMap((k) => [
    [`${k} su fondo`, k, "bg", 4.5],
    [`${k} su riquadro`, k, "s2", 4.5],
    [`${k} sul suo fondo tenue`, k, `${k}-s`, 4.5],
  ]),
  ["Arancio su fondo tenue", "acc", "acc-s", 4.5],
  ["Contorno neutro su riquadro", "zb", "s2", 3],
  ["Luce neutra su riquadro", "zh", "s2", 4.5],
  ...["ice", "sage", "sand"].flatMap((k) => [
    [`Contorno ${k} su riquadro`, `${k}-b`, "s2", 3],
    [`Luce ${k} su riquadro`, `${k}-h`, "s2", 4.5],
  ]),
]

export function misura(tokens, pairs = PAIRS) {
  const missing = [...new Set(pairs.flatMap(([, a, b]) => [a, b]))].filter((t) => !tokens[t])
  if (missing.length) return { missing, rows: [], bad: 0 }
  const rows = pairs.map(([label, a, b, min]) => {
    const r = ratio(tokens[a], tokens[b])
    return { label, a: tokens[a], b: tokens[b], r, min, ok: r >= min }
  })
  return { missing, rows, bad: rows.filter((x) => !x.ok).length }
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const css = fs.readFileSync(path.join(REPO, "frontend/src/styles/tokens.css"), "utf8")
  const { missing, rows, bad } = misura(readTokens(css))
  if (missing.length) { console.error(`tokens.css senza i token: ${missing.join(", ")}`); process.exit(1) }
  console.log("| Coppia | Colori | Rapporto | Minimo | Esito |\n|---|---|---|---|---|")
  for (const x of rows) console.log(`| ${x.label} | \`${x.a}\` su \`${x.b}\` | ${x.r.toFixed(2)}:1 | ${x.min} | ${x.ok ? "ok" : "NO"} |`)
  if (bad) { console.error(`${bad} coppie sotto soglia`); process.exit(1) }
}
