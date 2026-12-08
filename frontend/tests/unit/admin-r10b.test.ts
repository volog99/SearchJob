// R10(b) Admin: linguette secondo chi guarda, sottotitolo, salvataggio campo per campo e Annulla (F65).
import { describe, expect, test } from "bun:test"

import { adminSubtitle, adminTab } from "../../src/components/Admin/adminText"
import {
  emailChange,
  flagChange,
  nameChange,
  passwordChange,
} from "../../src/components/Admin/userEdit"

const user = {
  email: "anna@finta.example",
  full_name: "Anna Finta",
  is_superuser: false,
  is_active: true,
}

describe("linguette e sottotitolo", () => {
  test("Utenti solo con amministratore e più utenti, Errori sempre", () => {
    expect(adminTab(true, undefined)).toBe("utenti")
    expect(adminTab(true, "errori")).toBe("errori")
    expect(adminTab(false, "utenti")).toBe("errori")
    expect(adminTab(false, undefined)).toBe("errori")
  })
  test("i numeri che non ci sono non si scrivono", () => {
    expect(adminSubtitle(true, 3, 1)).toBe(
      "Solo l'amministratore vede questa pagina · 3 utenti · 1 errore aperto",
    )
    expect(adminSubtitle(true, null, 0)).toBe(
      "Solo l'amministratore vede questa pagina · nessun errore aperto",
    )
    expect(adminSubtitle(false, null, 2)).toBe("2 errori aperti")
    expect(adminSubtitle(false, null, null)).toBe(
      "Gli errori degli agenti AI, con la regola che li evita.",
    )
  })
})

describe("un campo alla volta", () => {
  test("nome: salva solo se cambia, vuoto ammesso, Annulla rimanda il vecchio", () => {
    expect(nameChange(user, " Anna Finta ")).toBeNull()
    expect(nameChange(user, "Bea")).toEqual({
      body: { full_name: "Bea" },
      undo: { full_name: "Anna Finta" },
      label: "nome → Bea",
    })
    expect(nameChange(user, "")).toEqual({
      body: { full_name: null },
      undo: { full_name: "Anna Finta" },
      label: "nome → Non indicato",
    })
    expect(nameChange({ ...user, full_name: null }, "")).toBeNull()
  })
  test("email non valida: messaggio e nulla da salvare", () => {
    expect(emailChange(user, "anna")).toEqual({
      error: "Indirizzo email non valido: resta anna@finta.example",
    })
    expect(emailChange(user, "anna@finta.example")).toBeNull()
    expect(emailChange(user, "bea@finta.example")).toMatchObject({
      body: { email: "bea@finta.example" },
      undo: { email: "anna@finta.example" },
    })
  })
  test("ruolo e stato", () => {
    expect(flagChange(user, "is_superuser", true)).toEqual({
      body: { is_superuser: true },
      undo: { is_superuser: false },
      label: "amministratore",
    })
    expect(flagChange(user, "is_active", false)?.label).toBe("non attivo")
    expect(flagChange(user, "is_active", true)).toBeNull()
  })
  test("password: due campi uguali di almeno 8, e non si annulla", () => {
    expect(passwordChange("", "")).toBeNull()
    expect(passwordChange("segreta-123", "")).toBeNull()
    expect(passwordChange("corta", "corta")).toEqual({
      error: "La password deve avere almeno 8 caratteri",
    })
    expect(passwordChange("segreta-123", "segreta-124")).toEqual({
      error: "Le password non coincidono: non la cambio",
    })
    expect(passwordChange("segreta-123", "segreta-123")).toEqual({
      body: { password: "segreta-123" },
      undo: null,
      label: "password cambiata (questa non si può annullare)",
    })
  })
})
