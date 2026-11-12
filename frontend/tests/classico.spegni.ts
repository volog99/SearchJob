// Modalità classica per i test di accesso, registrazione, utenti e password (spec 2026-11-12): «più utenti»
// acceso prima di loro e spento alla fine, così gli altri test girano come l'app vera (utente unico).
import { test } from "@playwright/test"
import { firstSuperuser, firstSuperuserPassword } from "./config.ts"

const API = process.env.VITE_API_URL ?? "http://localhost:8000"

test("modalità classica finita: torna l'utente unico", async ({ request }) => {
  const login = await request.post(`${API}/api/v1/login/access-token`, {
    form: { username: firstSuperuser, password: firstSuperuserPassword },
  })
  const headers = {
    Authorization: `Bearer ${(await login.json()).access_token}`,
  }
  const res = await request.put(`${API}/api/v1/settings/app`, {
    headers,
    data: { multi_user: false },
  })
  if (!res.ok())
    throw new Error(`Impostazione «più utenti» non salvata (${res.status()})`)
})
