import { describe, expect, test } from "bun:test"

import { errorText } from "../../src/lib/errorText"

describe("errorText", () => {
  test("usa il dettaglio del server, stringa o elenco", () => {
    expect(
      errorText({
        response: { status: 400, data: { detail: "Chiave non valida" } },
      }),
    ).toBe("Chiave non valida")
    expect(
      errorText({
        response: {
          status: 422,
          data: { detail: [{ msg: "a" }, { msg: "b" }] },
        },
      }),
    ).toBe("a; b")
    expect(errorText({ body: { detail: "Dal client" } })).toBe("Dal client")
  })
  test("frasi in italiano senza dettaglio", () => {
    expect(errorText({ response: { status: 403 } })).toContain("amministratore")
    expect(errorText({ response: { status: 500 } })).toContain("500")
    expect(
      errorText({ isAxiosError: true, message: "Network Error" }),
    ).toContain("connessione")
    expect(errorText(new Error("Network Error"))).toBe(
      "Operazione non riuscita",
    )
    expect(errorText(new Error("La ricerca sta impiegando troppo"))).toContain(
      "ricerca",
    )
    expect(errorText(undefined, "Riprova")).toBe("Riprova")
  })
})
