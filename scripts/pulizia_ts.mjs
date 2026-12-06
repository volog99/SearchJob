// Copia personale (spec pulizia §2): toglie i commenti da TypeScript, TSX, JavaScript e tsconfig con il compilatore
// TypeScript del frontend, senza minificare. Restano le direttive che servono a tsc e a Vite (`@ts-expect-error`,
// `/// <reference`, `@vite-ignore`). Se i token del file cambierebbero, il file resta intatto e si segnala.
// Uso: bun scripts/pulizia_ts.mjs <cartella frontend con node_modules> <file...> | @<elenco>
// Stampa su stdout il JSON [[file, nota], ...] dei file lasciati intatti.
import { readFileSync, writeFileSync } from "node:fs"
import { createRequire } from "node:module"
import { join } from "node:path"

const [frontend, ...args] = process.argv.slice(2)
const ts = createRequire(join(frontend, "package.json"))("typescript")
const KEEP = /^(\/\/\/\s*<reference|\/\/\s*@ts-|\/\*\s*@ts-|.*@vite-ignore)/
const files = args.flatMap((a) =>
  a.startsWith("@") ? readFileSync(a.slice(1), "utf8").split(/\r?\n/).filter(Boolean) : [a],
)

function kind(file) {
  if (file.endsWith(".tsx")) return ts.ScriptKind.TSX
  if (file.endsWith(".json")) return ts.ScriptKind.JSON
  if (file.endsWith(".js") || file.endsWith(".mjs")) return ts.ScriptKind.JS
  return ts.ScriptKind.TS
}

function leaves(sf) {
  const out = []
  const visit = (node) => {
    if (node.kind >= ts.SyntaxKind.FirstJSDocNode && node.kind <= ts.SyntaxKind.LastJSDocNode) return
    const children = node.getChildren(sf)
    if (children.length === 0) out.push(node)
    else for (const c of children) visit(c)
  }
  visit(sf)
  return out
}

function parse(file, text) {
  return ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true, kind(file))
}

function signature(file, text) {
  const sf = parse(file, text)
  return [sf.parseDiagnostics.length, ...leaves(sf).map((n) => `${n.kind}:${n.getText(sf)}`)].join("\n")
}

// Come _remove di pulizia_copia.py: gli a capo restano, una riga rimasta vuota sparisce.
function remove(text, spans) {
  const gone = new Uint8Array(text.length)
  for (const [s, e] of spans) for (let i = s; i < e; i++) if (text[i] !== "\n") gone[i] = 1
  const out = []
  let pos = 0
  for (const line of text.split(/(?<=\n)/)) {
    const end = pos + line.length
    const bodyEnd = pos + line.replace(/\r?\n$/, "").length
    let body = ""
    let touched = false
    for (let i = pos; i < bodyEnd; i++) {
      if (gone[i]) touched = true
      else body += text[i]
    }
    if (touched && body.trim() === "") {
      pos = end
      continue
    }
    if (touched && gone[bodyEnd - 1]) body = body.trimEnd()
    out.push(body + text.slice(bodyEnd, end))
    pos = end
  }
  return out.join("")
}

function clean(file, text) {
  const sf = parse(file, text)
  const seen = new Set()
  const spans = []
  const all = leaves(sf)
  // tra la fine di un token e l'inizio del successivo: commenti «iniziali» (dopo un a capo) e «finali» (sulla
  // stessa riga). Un intervallo che va oltre l'inizio del token dopo è testo JSX, non un commento.
  for (let i = 0; i < all.length; i++) {
    const start = all[i].getStart(sf)
    const before = i > 0 ? (ts.getTrailingCommentRanges(text, all[i - 1].end) ?? []) : []
    for (const c of [...before, ...(ts.getLeadingCommentRanges(text, all[i].pos) ?? [])]) {
      if (c.end > start || seen.has(c.pos)) continue
      seen.add(c.pos)
      if (!KEEP.test(text.slice(c.pos, c.end))) spans.push([c.pos, c.end])
    }
  }
  return remove(text, spans)
}

class Unsafe extends Error {}
const intact = []
for (const file of files) {
  const raw = readFileSync(file, "utf8")
  const bom = raw.startsWith("﻿") ? "﻿" : ""
  const text = raw.slice(bom.length)
  try {
    const out = clean(file, text)
    if (signature(file, out) !== signature(file, text)) throw new Unsafe("i token cambierebbero")
    writeFileSync(file, bom + out)
  } catch (err) {
    const reason = err instanceof Unsafe ? err.message : "il compilatore TypeScript non lo legge"
    intact.push([file, `copiato intatto: ${reason}`])
  }
}
process.stdout.write(JSON.stringify(intact))
