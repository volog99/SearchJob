// R7b, correzioni del critico (06/12/2026): barra a 4 segmenti, «Indietro», plurali, data all'italiana, indirizzo.
import { describe, expect, test } from "bun:test"

import {
  addressBody,
  previousStep,
  progressOf,
  stepOrder,
} from "../../src/components/Onboarding/onboardingState"
import { italianDate } from "../../src/components/Profile/sheetFields"
import { uploadedMessage } from "../../src/components/Profile/uploadText"

describe("barra di avanzamento del primo avvio", () => {
  test("4 segmenti: CV, AI, dati, cosa cerchi; la scelta del modello sta nel passo dell'AI", () => {
    expect(progressOf("cv")).toEqual({
      filled: 1,
      total: 4,
      label: "passo 1 di 4",
    })
    expect(progressOf("ai").filled).toBe(2)
    expect(progressOf("choice")).toEqual({
      filled: 2,
      total: 4,
      label: "passo 2 di 4",
    })
    expect(progressOf("data").label).toBe("passo 3 di 4")
    expect(progressOf("wishes")).toEqual({
      filled: 4,
      total: 4,
      label: "passo 4 di 4",
    })
  })
  test("la password, se serve, viene prima dei 4 passi", () => {
    expect(progressOf("vault")).toEqual({
      filled: 0,
      total: 4,
      label: "prima di cominciare",
    })
  })
})

describe("«Indietro»", () => {
  const order = stepOrder({ vaultReady: false, withChoice: true })
  test("riporta al passo di prima, e al primo non c'è", () => {
    expect(previousStep(order, "data")).toBe("choice")
    expect(previousStep(order, "choice")).toBe("ai")
    expect(previousStep(order, "cv")).toBeNull() // la password non si rifà: la cassaforte esiste già
    expect(previousStep(order, "vault")).toBeNull()
  })
  test("senza password il CV è il primo", () => {
    expect(
      previousStep(stepOrder({ vaultReady: true, withChoice: false }), "cv"),
    ).toBeNull()
  })
})

test("avviso di caricamento con il plurale giusto", () => {
  expect(uploadedMessage(1, true)).toBe(
    "1 documento caricato: alla fine dell'analisi vedrai i dati trovati",
  )
  expect(uploadedMessage(3, false)).toBe("3 documenti caricati")
  expect(uploadedMessage(1, false)).toBe("1 documento caricato")
})

test("data all'italiana nell'attestato", () => {
  expect(italianDate("2022-03-15")).toBe("15 marzo 2022")
  expect(italianDate("2022-03")).toBe("marzo 2022")
  expect(italianDate("2022")).toBe("2022")
  expect(italianDate("1/2/2022")).toBe("1/2/2022") // non riconosciuta: com'è
  expect(italianDate(undefined)).toBe("")
  expect(italianDate("2022-13-40")).toBe("2022-13-40")
})

test("l'indirizzo di casa è facoltativo e va in «location»", () => {
  expect(addressBody("  via Libia 12, Bologna ")).toEqual({
    location: { address: "via Libia 12, Bologna" },
  })
  expect(addressBody("   ")).toEqual({})
})

describe("«Ultima modifica» del profilo", () => {
  test("la riga dice l'ora e cosa si è cambiato, e resta finché non la si sostituisce", async () => {
    const { clearLastEdit, getLastEdit, lastEditLine, setLastEdit } =
      await import("../../src/components/Profile/lastEdit")
    const at = new Date(2026, 11, 6, 9, 5)
    expect(lastEditLine({ at, label: "attestato" })).toBe(
      "Ultima modifica alle 09:05: attestato.",
    )
    clearLastEdit()
    expect(getLastEdit()).toBeNull()
    setLastEdit({ at, label: "attestato", undo: async () => {} })
    expect(getLastEdit()?.label).toBe("attestato")
    clearLastEdit()
    expect(getLastEdit()).toBeNull()
  })
})
