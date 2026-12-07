// Regola W-1 (errori-ridisegno.md): su Windows Chromium non deve scegliere la porta locale a caso
// (`TcpPortRandomizationWin`), altrimenti `connect()` cade a caso con `net::ERR_NO_BUFFER_SPACE`.
import { expect, test } from "bun:test"
import { readFileSync } from "node:fs"

const config = readFileSync("playwright.config.ts", "utf8")

test("la configurazione di Playwright spegne TcpPortRandomizationWin su Windows", () => {
  expect(config).toContain("TcpPortRandomizationWin")
  expect(config).toContain("process.platform === 'win32'")
  // un solo --disable-features: Chromium onora solo l'ultimo, quindi l'elenco di Playwright va ripetuto qui
  expect(config.match(/--disable-features=/g)?.length).toBe(1)
})
