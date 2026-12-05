// Il passaggio animato vale solo tra pagine diverse: durante una View Transition il browser non consegna i clic,
// e scegliere un annuncio (che cambia solo i parametri dell'URL) perdeva il clic successivo (mappa.spec.ts).
import { expect, test } from "bun:test"

import { pageTransition } from "../../src/lib/pageTransition"

test("cambio di pagina animato, cambio dei soli parametri no", () => {
  expect(pageTransition.types({ pathChanged: true })).toEqual(["pagina"])
  expect(pageTransition.types({ pathChanged: false })).toBe(false)
})
