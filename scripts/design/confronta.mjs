// Confronto visivo (piano ridisegno, R10): % di pixel diversi per pagina tra l'app e il prototipo, a 1366×768 scala 1.
// È un indicatore di scostamento (dati e testi non coincidono mai al pixel), non un pass/fail.
// Prima: py -3 -I docs/design/prototipo/build.py
// Uso: SCRIPT=confronta.mjs OUT=cartella scripts/misure.sh   (PRIMA=cartella di un giro precedente, per le pagine
//      senza riferimento come il Monitor). Scrive <pagina>-app.png, -rif.png, -diff.png e stampa la tabella.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs"
import { createRequire } from "node:module"
import path from "node:path"
import { fileURLToPath, pathToFileURL } from "node:url"

import pixelmatch from "./pixelmatch.mjs"

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..")
const PROTO = "docs/design/prototipo/index.html"
const MOCKUP = "docs/superpowers/specs/2026-12-05-finestra-collaudo-mockup.html"

// [rotta dell'app, riferimento]: "#x" = rotta del prototipo, un percorso = file, null = nessun riferimento
export const PAGINE = [
  ["/", "#pannello"],
  ["/annunci", "#annunci"],
  ["/candidature", "#candidature"],
  ["/cv", "#cv"],
  ["/profilo", "#profilo"],
  ["/preferenze", "#preferenze"],
  ["/aziende", "#aziende"],
  ["/contatti", "#contatti"],
  ["/obblighi", "#obblighi"],
  ["/collegamenti", "#collegamenti"],
  ["/statistiche", "#risultati"],
  ...[
    "generale",
    "fonti",
    "valutazione",
    "candidature",
    "notifiche",
    "ai",
    "sicurezza",
    "manutenzione",
    "registro",
    "avanzate",
  ].map((s) => [`/settings/${s}`, `#impostazioni-${s}`]),
  ["/admin", "#admin"],
  ["/collaudo", MOCKUP],
  ["/monitor", null],
]

/** Confronta due immagini RGBA della stessa misura: { diversi, percentuale, differenza }. */
export function confronta(a, b, width, height) {
  const differenza = new Uint8Array(width * height * 4)
  const diversi = pixelmatch(a, b, differenza, width, height, {
    threshold: 0.1,
  })
  return {
    diversi,
    percentuale: Math.round((diversi / (width * height)) * 10000) / 100,
    differenza,
  }
}

export function riga(pagina, riferimento, percentuale) {
  const pct =
    percentuale === null ? "—" : `${String(percentuale).replace(".", ",")}%`
  return `| ${pagina} | ${riferimento ?? "—"} | ${pct} |`
}

const W = 1366
const H = 768

// PNG <-> RGBA con il canvas del browser: nessuna libreria per i PNG
async function pixel(tool, png) {
  const b64 = await tool.evaluate(async (src) => {
    const img = new Image()
    img.src = `data:image/png;base64,${src}`
    await img.decode()
    const c = Object.assign(document.createElement("canvas"), {
      width: img.width,
      height: img.height,
    })
    const ctx = c.getContext("2d")
    ctx.drawImage(img, 0, 0)
    const data = ctx.getImageData(0, 0, c.width, c.height).data
    let s = ""
    for (let i = 0; i < data.length; i += 32768)
      s += String.fromCharCode(...data.subarray(i, i + 32768))
    return btoa(s)
  }, png.toString("base64"))
  return new Uint8Array(Buffer.from(b64, "base64"))
}

async function png(tool, rgba) {
  const b64 = await tool.evaluate(
    ([src, w, h]) => {
      const data = Uint8ClampedArray.from(atob(src), (ch) => ch.charCodeAt(0))
      const c = Object.assign(document.createElement("canvas"), {
        width: w,
        height: h,
      })
      c.getContext("2d").putImageData(new ImageData(data, w, h), 0, 0)
      return c.toDataURL("image/png").split(",")[1]
    },
    [Buffer.from(rgba).toString("base64"), W, H],
  )
  return Buffer.from(b64, "base64")
}

async function scatta(page, url) {
  await page.goto("about:blank") // il prototipo cambia pagina con il solo #: si ricarica da zero
  await page.goto(url, { waitUntil: "networkidle" })
  await page.evaluate(() => document.fonts.ready)
  await page.waitForTimeout(500)
  return page.screenshot({ animations: "disabled", caret: "hide" })
}

async function main() {
  const require = createRequire(`${process.cwd()}/`)
  const { chromium } = require("@playwright/test")
  const WEB = process.env.WEB ?? "http://localhost:5173"
  const API = process.env.API ?? "http://localhost:8000"
  const OUT = process.env.OUT ?? "/tmp/searchjob-confronto"
  if (!existsSync(path.join(REPO, PROTO)))
    throw new Error(
      "Prototipo non costruito: py -3 -I docs/design/prototipo/build.py",
    )
  mkdirSync(OUT, { recursive: true })

  const body = new URLSearchParams({
    username: process.env.FIRST_SUPERUSER,
    password: process.env.FIRST_SUPERUSER_PASSWORD,
  })
  const login = await fetch(`${API}/api/v1/login/access-token`, {
    method: "POST",
    body,
  })
  const token = (await login.json()).access_token

  const browser = await chromium.launch(
    process.env.PW_CHROMIUM ? { executablePath: process.env.PW_CHROMIUM } : {},
  )
  const ctx = await browser.newContext({
    viewport: { width: W, height: H },
    deviceScaleFactor: 1,
    colorScheme: "dark",
    reducedMotion: "reduce",
  })
  await ctx.addInitScript((v) => localStorage.setItem("access_token", v), token)
  const page = await ctx.newPage()
  const tool = await ctx.newPage()
  console.log("| Pagina | Riferimento | Pixel diversi |\n|---|---|---|")
  for (const [rotta, rif] of PAGINE) {
    const nome = rotta.replace(/\W+/g, "_").replace(/^_/, "") || "pannello"
    const app = await scatta(page, `${WEB}${rotta}`)
    writeFileSync(path.join(OUT, `${nome}-app.png`), app)
    let atteso = null
    if (rif) {
      const url = rif.startsWith("#")
        ? `${pathToFileURL(path.join(REPO, PROTO))}${rif}`
        : String(pathToFileURL(path.join(REPO, rif)))
      atteso = await scatta(page, url)
      writeFileSync(path.join(OUT, `${nome}-rif.png`), atteso)
    } else if (process.env.PRIMA) {
      const vecchio = path.join(process.env.PRIMA, `${nome}-app.png`)
      if (existsSync(vecchio)) atteso = readFileSync(vecchio)
    }
    let percentuale = null
    if (atteso) {
      const r = confronta(
        await pixel(tool, atteso),
        await pixel(tool, app),
        W,
        H,
      )
      percentuale = r.percentuale
      writeFileSync(
        path.join(OUT, `${nome}-diff.png`),
        await png(tool, r.differenza),
      )
    }
    console.log(
      riga(
        rotta,
        rif?.startsWith("#") ? rif : rif ? "mockup" : null,
        percentuale,
      ),
    )
  }
  await browser.close()
}

if (
  process.argv[1] &&
  path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)
)
  await main()
