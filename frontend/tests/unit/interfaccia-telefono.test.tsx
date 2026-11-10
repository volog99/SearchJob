// Difetti del controllo automatico dell'interfaccia (telefono 390px, pulsanti spenti, nomi accessibili).
import { describe, expect, test } from "bun:test"
import { readdirSync, readFileSync, statSync } from "node:fs"
import { join } from "node:path"
import { renderToStaticMarkup } from "react-dom/server"

import DisabledHint from "../../src/components/Common/DisabledHint"
import {
  applyRuleHint,
  backupHint,
  convocationHint,
  jobInputHint,
  mailAccountHint,
  prepareHint,
} from "../../src/components/Common/disabledReasons"
import { ProfileSelect } from "../../src/components/Common/ProfileSelect"
import {
  SidebarMenuButton,
  SidebarProvider,
} from "../../src/components/ui/sidebar"

const SRC = join(import.meta.dir, "../../src")

function* tsxFiles(dir: string): Generator<string> {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name)
    if (statSync(path).isDirectory()) {
      if (name !== "client") yield* tsxFiles(path)
    } else if (name.endsWith(".tsx")) yield path
  }
}

const LONG = "Mario Finti — Magazzino e logistica (profilo completo di prova)"

describe("selettore del profilo nella barra in alto", () => {
  test("nome lungo: troncato con ellissi e intero nel title", () => {
    const html = renderToStaticMarkup(
      <ProfileSelect
        profiles={[{ id: "a", name: LONG }]}
        activeId="a"
        onChange={() => {}}
      />,
    )
    expect(html).toContain(`title="${LONG}"`)
    expect(html).toMatch(/<select[^>]*class="[^"]*\btruncate\b/)
    expect(html).toMatch(/<select[^>]*class="[^"]*\bmin-w-0\b/)
    expect(html).toMatch(/<label[^>]*class="[^"]*\bmin-w-0\b/)
    // la parola «Profilo» si nasconde sugli schermi stretti
    expect(html).toMatch(/<span class="[^"]*\bhidden\b[^"]*sm:inline/)
  })

  test("nome vuoto o assente: nessun errore e un'etichetta leggibile", () => {
    const html = renderToStaticMarkup(
      <ProfileSelect
        profiles={[
          { id: "a", name: "" },
          { id: "b", name: null },
        ]}
        activeId="a"
        onChange={() => {}}
      />,
    )
    expect(html).toContain('title="Profilo senza nome"')
    expect(html.match(/Profilo senza nome<\/option>/g)).toHaveLength(2)
  })
})

describe("pulsanti spenti con la spiegazione", () => {
  test("Analizza annuncio", () => {
    expect(jobInputHint("", "  ")).toBe(
      "Incolla il link o il testo dell'annuncio.",
    )
    expect(jobInputHint("https://x.it/1", "")).toBeNull()
    expect(jobInputHint("", "Magazziniere")).toBeNull()
  })

  test("Prepara selezionate", () => {
    expect(prepareHint(0)).toBe("Spunta almeno un'azienda nella tabella.")
    expect(prepareHint(2)).toBeNull()
  })

  test("Aggiungi convocazione", () => {
    expect(convocationHint("")).toBe("Scegli prima data e ora.")
    expect(convocationHint("2026-11-20T09:00")).toBeNull()
  })

  test("Salva account", () => {
    expect(mailAccountHint("", "")).toBe(
      "Scrivi l'indirizzo email e la password per le app.",
    )
    expect(mailAccountHint("a@b.it", "")).toBe("Scrivi la password per le app.")
    expect(mailAccountHint("", "x")).toBe("Scrivi l'indirizzo email.")
    expect(mailAccountHint("a@b.it", "x")).toBeNull()
  })

  test("Crea backup ora e Ripristina", () => {
    expect(backupHint("", false)).toBe(
      "Per il backup scrivi la master password; per ripristinare scegli anche il file .sjbak.",
    )
    expect(backupHint("pw", false)).toBe(
      "Per ripristinare scegli il file di backup (.sjbak).",
    )
    expect(backupHint("pw", true)).toBeNull()
  })

  test("la spiegazione si vede vicino al pulsante e gli è collegata", () => {
    const html = renderToStaticMarkup(
      <DisabledHint id="h1" reason="Scegli prima data e ora." />,
    )
    expect(html).toContain('id="h1"')
    expect(html).toContain("Scegli prima data e ora.")
    expect(renderToStaticMarkup(<DisabledHint id="h1" reason={null} />)).toBe(
      "",
    )
  })
})

describe("nomi accessibili e testi di sviluppo", () => {
  test("ogni pulsante solo icona ha un nome (aria-label, title o sr-only)", () => {
    const missing: string[] = []
    for (const file of tsxFiles(SRC)) {
      const code = readFileSync(file, "utf8").replace(/\s+/g, " ")
      const re =
        /<Button\b((?:[^>]|=>)*?)size="icon"((?:[^>]|=>)*?)>(.*?)<\/Button>/g
      for (const m of code.matchAll(re)) {
        const named = /aria-label|title=|sr-only/.test(m[0])
        if (!named)
          missing.push(`${file.slice(SRC.length)}: ${m[0].slice(0, 80)}`)
      }
    }
    expect(missing).toEqual([])
  })

  test("un pulsante solo icona rimpicciolito (size-6…9) torna a 40px sul telefono", () => {
    const small: string[] = []
    for (const file of tsxFiles(SRC)) {
      const code = readFileSync(file, "utf8").replace(/\s+/g, " ")
      const re = /<Button\b((?:[^>]|=>)*?)size="icon"((?:[^>]|=>)*?)>/g
      for (const m of code.matchAll(re)) {
        if (
          /className="[^"]*\bsize-[6-9]\b/.test(m[0]) &&
          !/touch:size-1\d/.test(m[0])
        )
          small.push(`${file.slice(SRC.length)}: ${m[0].slice(0, 80)}`)
      }
    }
    expect(small).toEqual([])
  })

  test("nessun segnaposto «in arrivo» o «prossima versione» nell'interfaccia", () => {
    const found = [...tsxFiles(SRC)].filter((f) =>
      />[^<]*\b(in arrivo|prossima versione)\b[^<]*</.test(
        readFileSync(f, "utf8").replace(/\s+/g, " "),
      ),
    )
    expect(found).toEqual([])
  })
})

describe("«Applica» in /errori spiega perché è spento", () => {
  test("senza testo chiede la regola", () => {
    expect(applyRuleHint("  ", false, "", 3)).toBe(
      "Scrivi la regola o premi «Proponi soluzione».",
    )
  })
  test("ruolo sconosciuto: chiede di sceglierlo", () => {
    expect(applyRuleHint("regola", true, "", 3)).toBe(
      "Scegli il ruolo a cui applicare la regola.",
    )
  })
  test("ruolo sconosciuto e nessun ruolo nell'elenco", () => {
    expect(applyRuleHint("regola", true, "", 0)).toBe(
      "Non riesco a caricare l'elenco dei ruoli: ricarica la pagina.",
    )
  })
  test("tutto pronto: nessun motivo", () => {
    expect(applyRuleHint("regola", true, "cv_writer", 3)).toBeNull()
    expect(applyRuleHint("regola", false, "", 0)).toBeNull()
  })
})

// Un tooltip nascosto resta un livello di Radix e si prende il primo Esc: la barra sul telefono non si chiudeva.
describe("tooltip dei pulsanti della barra laterale", () => {
  const render = (open: boolean) =>
    renderToStaticMarkup(
      <SidebarProvider defaultOpen={open}>
        <SidebarMenuButton tooltip="Aspetto">Aspetto</SidebarMenuButton>
      </SidebarProvider>,
    )

  test("barra aperta (o telefono): niente tooltip montato", () => {
    expect(render(true)).not.toContain("data-state=")
  })

  test("barra chiusa: il tooltip c'è", () => {
    expect(render(false)).toContain('data-state="closed"')
  })
})
