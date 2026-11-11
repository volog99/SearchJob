// L'interfaccia è in italiano: nessuna etichetta inglese rimasta dal template (es. «Set Password»).
import { describe, expect, test } from "bun:test"
import { readdirSync, readFileSync, statSync } from "node:fs"
import { join } from "node:path"

const SRC = join(import.meta.dir, "../../src")
const SKIP = new Set(["client", "ui"]) // codice generato e componenti base senza testo
const ENGLISH =
  />\s*(Set Password|Save|Cancel|Delete|Submit|Loading\.\.\.|Log ?in|Sign up|Forgot password\??|Full name|Confirm password|Edit user|Add user)\s*</

function* tsxFiles(dir: string): Generator<string> {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name)
    if (statSync(path).isDirectory()) {
      if (!SKIP.has(name)) yield* tsxFiles(path)
    } else if (name.endsWith(".tsx")) yield path
  }
}

describe("testi dell'interfaccia", () => {
  test("nessuna etichetta inglese nei componenti e nelle pagine", () => {
    const found = [...tsxFiles(SRC)].filter((f) =>
      ENGLISH.test(readFileSync(f, "utf8").replace(/\s+/g, " ")),
    )
    expect(found).toEqual([])
  })
})

function* sources(dir: string): Generator<string> {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name)
    if (statSync(path).isDirectory()) {
      if (name !== "client") yield* sources(path)
    } else if (/\.tsx?$/.test(name)) yield path
  }
}

describe("«Dashboard» ed «Email» come nomi di sezione", () => {
  test("nessun testo visibile «Dashboard» né sezione o canale «Email»", () => {
    const found: string[] = []
    for (const f of sources(SRC)) {
      const code = readFileSync(f, "utf8")
        .split("\n")
        .filter((l) => !/^\s*(import|\/\/|\*)|from "|import\("/.test(l)) // anche gli import pigri
        .join("\n")
      if (
        /["'>`][^"'<>`\n]*\bDashboard\b[^"'<>`\n]*["'<`]/.test(code) ||
        /group\("Email"\)|\? "Email"|[">]Email per le candidature|"Email,/.test(
          code,
        )
      )
        found.push(f.slice(SRC.length))
    }
    expect(found).toEqual([])
  })
})
