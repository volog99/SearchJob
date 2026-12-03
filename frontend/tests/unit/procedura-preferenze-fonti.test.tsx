// Lotto C della verifica dell'interfaccia: procedura guidata, Preferenze, storie, fonti, utenti.
import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"

import { ADD_USER_DEFAULTS } from "../../src/components/Admin/addUserDefaults"
import { highlightValue } from "../../src/components/Common/catalogValue"
import {
  menuLockHint,
  sourceSwitch,
} from "../../src/components/Common/disabledReasons"
import { wishesBody } from "../../src/components/Onboarding/wishes"
import { minMaxError } from "../../src/components/Settings/numberInput"
import { runningTaskOf } from "../../src/components/Tasks/runningTask"

const SRC = join(import.meta.dir, "../../src")
const source = (path: string) => readFileSync(join(SRC, path), "utf8")

describe("procedura guidata", () => {
  test("la zona è il comune scelto con la stessa ricerca delle Preferenze", () => {
    const wizard = source("components/Onboarding/Wizard.tsx")
    expect(wizard).toContain("<ZonePicker")
    expect(wizard).not.toContain("setZone(e.target.value)")
    // la zona è nella sezione Retribuzione e luogo da S5 (pagina divisa)
    expect(source("components/Preferences/SalaryPlaceSection.tsx")).toContain(
      "<ZonePicker",
    )
  })
  test("mansioni e zona: valori vuoti non rompono nulla", () => {
    expect(wishesBody("", null)).toEqual({ roles_wanted: [], zone: null })
    expect(wishesBody(" Magazziniere, ,Carrellista ", "Bergamo")).toEqual({
      roles_wanted: ["Magazziniere", "Carrellista"],
      zone: "Bergamo",
    })
  })
  test("menu laterale spento con il motivo finché la procedura è aperta", () => {
    expect(menuLockHint({ initialized: false })).toContain("procedura guidata")
    expect(menuLockHint({ initialized: true })).toBeNull()
    expect(menuLockHint(undefined)).toBeNull() // stato non ancora letto: menu normale
    const sidebar = source("components/Sidebar/AppSidebar.tsx")
    expect(sidebar).toContain("menuLockHint(useVaultStatus().data)")
    expect(sidebar).toContain('<DisabledHint id="menu-lock"')
    expect(source("components/Sidebar/Main.tsx")).toContain(
      'aria-describedby="menu-lock"',
    )
  })
})

describe("Preferenze", () => {
  test("minimo maggiore del massimo: messaggio e niente salvataggio", () => {
    expect(minMaxError(1200, 1000)).toBe(
      "Il minimo non può superare il massimo",
    )
    expect(minMaxError(1000, 1200)).toBeNull()
    expect(minMaxError(1000, 1000)).toBeNull()
    expect(minMaxError(null, 1000)).toBeNull() // vuoto = nessun limite
    expect(minMaxError(1200, undefined)).toBeNull()
  })
  test("Invio sceglie la voce evidenziata: la prima del catalogo", () => {
    expect(highlightValue(["bergamo", "bergamo-alta"], true, false)).toBe(
      "bergamo",
    )
    expect(highlightValue([], true, false)).toBe("__custom")
    expect(highlightValue([], false, false)).toBe("")
    // elenco della ricerca precedente: nessuna voce, così Invio non sceglie un comune sbagliato
    expect(highlightValue(["milano"], true, true)).toBe("")
  })
})

describe("storie del profilo", () => {
  const stories = source("components/Profile/Stories.tsx")
  test("«Elimina» chiede conferma con il dialogo dell'app", () => {
    expect(stories).toContain("useConfirm")
    expect(stories).not.toContain("window.confirm")
  })
  test("titolo della storia: area tattile ≥ 40px", () => {
    expect(stories).toMatch(
      /aria-label="Titolo della storia"\s+className="[^"]*touch:min-h-10/,
    )
  })
})

describe("Impostazioni › Ricerca", () => {
  test("«Gestisci le fonti»: area tattile ≥ 40px", () => {
    const section = source("components/Settings/JobSearchSection.tsx")
    expect(section).toMatch(
      /className="[^"]*touch:py-2\.5[^"]*"\s*>\s*Gestisci le fonti/,
    )
  })
})

describe("utenti nuovi", () => {
  test("nascono attivi, salvo scelta esplicita", () => {
    expect(ADD_USER_DEFAULTS.is_active).toBe(true)
    expect(ADD_USER_DEFAULTS.is_superuser).toBe(false)
  })
})

describe("fonti", () => {
  const tasks = [
    { kind: "search.run", status: "running" },
    { kind: "discovery.run", status: "done" },
  ]
  test("«Cerca nuove fonti» ritrova il lavoro in corso", () => {
    expect(runningTaskOf(tasks, "discovery.run")).toBeUndefined()
    const running = [...tasks, { kind: "discovery.run", status: "queued" }]
    expect(runningTaskOf(running, "discovery.run")?.status).toBe("queued")
    expect(runningTaskOf(undefined, "discovery.run")).toBeUndefined()
  })
  test("senza chiave l'interruttore è spento, con il motivo", () => {
    const reason =
      "Serve la chiave Adzuna: inseriscila in Impostazioni → Chiavi API."
    expect(
      sourceSwitch({ kind: "adzuna", status: "attiva", key_missing: reason }),
    ).toEqual({ checked: false, disabled: true, reason })
    expect(
      sourceSwitch({ kind: "adzuna", status: "attiva", key_missing: null }),
    ).toEqual({ checked: true, disabled: false, reason: null })
    expect(sourceSwitch({ kind: "manual", status: "attiva" }).disabled).toBe(
      true,
    )
  })
})

describe("ricerca nel catalogo", () => {
  test("il campo di ricerca ha un nome: cmdk lo prende dal `label` di Command, non da aria-label", () => {
    // cmdk mette aria-labelledby verso la sua etichetta nascosta: senza `label` il nome è vuoto
    const picker = source("components/Common/CatalogPicker.tsx")
    expect(picker).toMatch(/<Command\b[^>]*\blabel="Cerca"/)
  })
})
