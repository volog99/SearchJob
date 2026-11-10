// Rapporti di contrasto WCAG 2.1 delle coppie di spec §2.1, letti dai token di frontend/src/index.css.
// Uso: node scripts/design/contrasti.mjs   (esce con 1 se un token manca o una coppia non passa)
import fs from "node:fs"
import path from "node:path"
import { fileURLToPath } from "node:url"

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..")
const css = fs.readFileSync(path.join(REPO, "frontend/src/index.css"), "utf8")
const tokens = Object.fromEntries([...css.matchAll(/--([\w-]+):\s*(#[0-9a-fA-F]{6})\b/g)].map((m) => [m[1], m[2].toUpperCase()]))

// ruolo della spec → nome del token
const ROLE = {
  bg: "background", s1: "card", s2: "surface-2", s3: "surface-3", border: "border", borderStrong: "border-strong",
  text: "foreground", text2: "foreground-secondary", muted: "muted-foreground",
  primary: "primary", primaryHover: "primary-hover", primarySoft: "primary-soft", onPrimary: "primary-foreground",
  secondary: "secondary", onSecondary: "foreground", ai: "ai", aiSoft: "ai-soft",
  success: "success", successSoft: "success-soft", warning: "warning", warningSoft: "warning-soft",
  error: "destructive", errorSoft: "destructive-soft", info: "info", infoSoft: "info-soft",
}
const missing = Object.values(ROLE).filter((t) => !tokens[t])
if (missing.length) {
  console.error(`file senza token della direzione A (mancano: ${missing.join(", ")})`)
  process.exit(1)
}

const lum = (hex) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}
export const ratio = (a, b) => { const [h, l] = [lum(a), lum(b)].sort((x, y) => y - x); return ((h + 0.05) / (l + 0.05)).toFixed(2) }

export const PAIRS = [
  ["Testo primario su fondo", "text", "bg"], ["Testo primario su superficie 3", "text", "s3"],
  ["Testo secondario su fondo", "text2", "bg"], ["Testo secondario su superficie 3", "text2", "s3"],
  ["Testo muto su fondo", "muted", "bg"], ["Testo muto su superficie 2", "muted", "s2"],
  ["Primario (link, testo) su fondo", "primary", "bg"], ["Primario su superficie 2", "primary", "s2"],
  ["Testo su pulsante primario", "onPrimary", "primary"], ["Testo su primario hover", "onPrimary", "primaryHover"],
  ["Primario su tenue (chip)", "primary", "primarySoft"], ["Testo su secondario", "onSecondary", "secondary"],
  ["AI su fondo", "ai", "bg"], ["AI su tenue (chip)", "ai", "aiSoft"],
  ["Successo su fondo", "success", "bg"], ["Successo su tenue", "success", "successSoft"],
  ["Attenzione su fondo", "warning", "bg"], ["Attenzione su tenue", "warning", "warningSoft"],
  ["Errore su fondo", "error", "bg"], ["Errore su tenue", "error", "errorSoft"],
  ["Info su fondo", "info", "bg"], ["Info su tenue", "info", "infoSoft"],
  ["Bordo su fondo (≥ 1,5 basta)", "border", "bg"], ["Bordo forte su superficie 1 (icone/campi ≥ 3)", "borderStrong", "s1"],
]
const need = (label) => (/Bordo su/.test(label) ? 1.5 : /≥ 3|chip|Primario su tenue/.test(label) ? 3 : 4.5)

let bad = 0
console.log("| Coppia | Colori | Rapporto | Esito |\n|---|---|---|---|")
for (const [label, fg, bg] of PAIRS) {
  const a = tokens[ROLE[fg]], b = tokens[ROLE[bg]]
  const r = ratio(a, b)
  const ok = +r >= need(label)
  if (!ok) bad++
  console.log(`| ${label} | \`${a}\` su \`${b}\` | ${r}:1 | ${ok ? "ok" : "NO"} |`)
}
if (bad) { console.error(`${bad} coppie sotto soglia`); process.exit(1) }
