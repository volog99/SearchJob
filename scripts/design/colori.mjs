// Regola «niente colori scritti nei componenti» (spec ridisegno variante F §2.5).
// Cerca in frontend/src/**/*.{ts,tsx,css} (esclusi styles/tokens.css, vendor/, client/, routeTree.gen.ts):
//   - #rgb / #rrggbb, rgb(, rgba(, hsl(, hsla(, oklch(, oklab(, color-mix(;
//   - classi Tailwind di tavolozza (text-red-500, bg-[#…], border-zinc-700, bg-white);
//   - --acc (e -h, -s) fuori dai componenti «scala» (Quadrant, Scale, Logo, DayClock, BudgetBar).
// Eccezione: commento `colori-ok: <motivo>` sulla stessa riga; contate e stampate.
// Uso: node scripts/design/colori.mjs            elenco completo, esce con 1 se ce n'è almeno uno
//      node scripts/design/colori.mjs --conta    esce con 1 se compare una voce file:regola assente da scripts/design/colori-base.txt
import fs from "node:fs"
import path from "node:path"
import { fileURLToPath } from "node:url"

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..")
const PALETTE =
  "slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose"
const UTIL =
  "text|bg|border|ring|fill|stroke|from|to|via|divide|outline|decoration|shadow|accent|caret|placeholder"
const RULES = [
  [
    "esadecimale",
    /(?<![\w&/-])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b(?!-)/,
  ],
  ["funzione colore", /\b(?:rgba?|hsla?|oklch|oklab|color-mix)\(/],
  [
    "classe di tavolozza",
    new RegExp(
      String.raw`(?<![\w-])(?:[\w:-]+:)?-?(?:${UTIL})-(?:(?:${PALETTE})-\d{2,3}|(?:white|black)\b|\[#)`,
    ),
  ],
]
const ACC = /--acc(?:-[hs])?\b/
const ACC_OK = /(?:Quadrant|Scale|Logo|DayClock|BudgetBar)\.(?:tsx?|css)$/
const SKIP = [
  /(^|\/)styles\/tokens\.css$/,
  /(^|\/)vendor\//,
  /(^|\/)client\//,
  /routeTree\.gen\.ts$/,
]

function* walk(dir) {
  for (const n of fs.readdirSync(dir)) {
    const p = path.join(dir, n)
    if (fs.statSync(p).isDirectory()) yield* walk(p)
    else if (/\.(tsx?|css)$/.test(n)) yield p
  }
}

/** Scansiona `srcDir`; dà { violations: [{file,line,regola,testo}], exceptions: [{file,line,motivo}] }. */
export function scan(srcDir) {
  const violations = [],
    exceptions = []
  for (const f of walk(srcDir)) {
    const rel = path.relative(srcDir, f).split(path.sep).join("/")
    if (SKIP.some((re) => re.test(rel))) continue
    fs.readFileSync(f, "utf8")
      .split(/\r?\n/)
      .forEach((text, i) => {
        const found = RULES.filter(([, re]) => re.test(text)).map(([n]) => n)
        if (ACC.test(text) && !ACC_OK.test(rel))
          found.push("arancio fuori dalle scale")
        if (!found.length) return
        const ok = text.match(/colori-ok:\s*(\S.*?)(?:\s*\*\/|\s*-->)?\s*$/)
        if (ok) exceptions.push({ file: rel, line: i + 1, motivo: ok[1] })
        else
          for (const regola of found)
            violations.push({
              file: rel,
              line: i + 1,
              regola,
              testo: text.trim().slice(0, 100),
            })
      })
  }
  return { violations, exceptions }
}

/** Violazioni non presenti nella base (voci `file:regola`): una voce nuova è un errore anche a numero invariato. */
export function nuove(violations, base) {
  const noti = new Set(base)
  return violations.filter((v) => !noti.has(`${v.file}:${v.regola}`))
}

if (
  process.argv[1] &&
  path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)
) {
  const { violations, exceptions } = scan(path.join(REPO, "frontend/src"))
  for (const e of exceptions)
    console.log(`eccezione  ${e.file}:${e.line}  colori-ok: ${e.motivo}`)
  console.log(
    `colori scritti: ${violations.length}; eccezioni dichiarate: ${exceptions.length}`,
  )
  if (process.argv.includes("--conta")) {
    const base = fs
      .readFileSync(path.join(REPO, "scripts/design/colori-base.txt"), "utf8")
      .split(/\r?\n/)
      .map((r) => r.trim())
      .filter(Boolean)
    const nuovi = nuove(violations, base)
    if (nuovi.length) {
      for (const v of nuovi.slice(0, 40))
        console.error(`${v.file}:${v.line}  ${v.regola}  ${v.testo}`)
      console.error(
        `colori scritti nuovi (assenti da scripts/design/colori-base.txt, voci file:regola): ${nuovi.length}`,
      )
      process.exit(1)
    }
    const presenti = new Set(violations.map((v) => `${v.file}:${v.regola}`))
    const sparite = base.filter((b) => !presenti.has(b))
    if (sparite.length)
      console.log(
        `voci sparite (toglile da colori-base.txt): ${sparite.join(", ")}`,
      )
  } else {
    for (const v of violations)
      console.error(`${v.file}:${v.line}  ${v.regola}  ${v.testo}`)
    if (violations.length) process.exit(1)
  }
}
